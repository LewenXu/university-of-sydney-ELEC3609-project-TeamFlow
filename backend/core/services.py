from django.core.exceptions import ValidationError
from django.db import transaction

from .audit import edit_changes, edit_snapshot
from .models import ActiveSlot, CustomUser, ManagerProfile, Player, Team


class LeagueService:
    @staticmethod
    def _eligible_manager(manager):
        user = CustomUser.objects.select_for_update().get(pk=manager.user_id)
        if not user.is_active or user.role != CustomUser.Role.MANAGER:
            raise ValidationError("An active manager account is required.")
        return ManagerProfile.objects.get(pk=manager.pk)

    @staticmethod
    def _assigned_manager(manager):
        locked_manager = LeagueService._eligible_manager(manager)
        if not locked_manager.team_id:
            raise ValidationError("Choose an active team before managing its roster.")
        team = Team.objects.select_for_update().get(pk=locked_manager.team_id)
        if team.status != Team.Status.ACTIVE:
            raise ValidationError("Only active teams can manage players and lineups.")
        locked_manager = ManagerProfile.objects.select_for_update().get(pk=manager.pk)
        if locked_manager.team_id != team.pk:
            raise ValidationError("Your team appointment changed. Refresh before continuing.")
        locked_manager.team = team
        return locked_manager

    @staticmethod
    @transaction.atomic
    def assign_manager_to_team(manager, team):
        locked_manager = LeagueService._eligible_manager(manager)
        if locked_manager.team_id is not None:
            raise ValidationError("This manager already has a team. Withdraw before requesting another appointment.")
        locked_team = Team.objects.select_for_update().get(pk=team.pk)
        locked_manager = ManagerProfile.objects.select_for_update().get(pk=manager.pk)
        if locked_manager.team_id is not None:
            raise ValidationError("This manager already has a team.")
        if locked_team.status != Team.Status.ACTIVE:
            raise ValidationError("Only active teams can accept a manager.")
        owner = ManagerProfile.objects.filter(team=locked_team).exclude(pk=locked_manager.pk).first()
        if owner:
            raise ValidationError("That team already has a manager.")
        locked_manager.team = locked_team
        locked_manager.save(update_fields=["team"])
        return locked_manager

    @staticmethod
    @transaction.atomic
    def replace_team_manager(manager, team):
        """Validate the incoming manager before changing either appointment."""
        incoming = LeagueService._eligible_manager(manager)
        locked_team = Team.objects.select_for_update().get(pk=team.pk)
        incoming = ManagerProfile.objects.select_for_update().get(pk=manager.pk)
        if locked_team.status != Team.Status.ACTIVE:
            raise ValidationError("Only active teams can replace a manager.")
        if incoming.team_id is not None:
            raise ValidationError("The replacement manager must be unassigned.")
        current = ManagerProfile.objects.select_for_update().filter(team=locked_team).first()
        if current is None:
            raise ValidationError("This team has no manager to replace; use Assign.")
        current.team = None
        current.save(update_fields=["team"])
        incoming.team = locked_team
        incoming.save(update_fields=["team"])
        return incoming

    @staticmethod
    @transaction.atomic
    def withdraw_manager(manager):
        CustomUser.objects.select_for_update().get(pk=manager.user_id)
        locked_manager = ManagerProfile.objects.select_for_update().get(pk=manager.pk)
        locked_manager.team = None
        locked_manager.save(update_fields=["team"])
        return locked_manager

    @staticmethod
    @transaction.atomic
    def sign_player(manager, validated_data):
        locked_manager = LeagueService._assigned_manager(manager)
        data = dict(validated_data)
        data.pop("team", None)
        data.pop("status", None)
        data.pop("status_id", None)
        return Player.objects.create(team=locked_manager.team, status_id=Player.Status.ACTIVE, **data)

    @staticmethod
    @transaction.atomic
    def assign_active_slot(manager, player_id, slot_number):
        if slot_number not in range(1, 6):
            raise ValidationError("Active slot must be between 1 and 5.")
        locked_manager = LeagueService._assigned_manager(manager)
        player = Player.objects.select_for_update().filter(pk=player_id, team=locked_manager.team).first()
        if not player:
            raise ValidationError("The selected player does not belong to your team.")
        if player.status_id != Player.Status.ACTIVE:
            raise ValidationError("Only active players can enter the active lineup.")
        if ActiveSlot.objects.filter(player=player).exists():
            raise ValidationError("This player already occupies an active slot. Return them to the waitlist first.")
        if ActiveSlot.objects.filter(team=locked_manager.team, slot_number=slot_number).exists():
            raise ValidationError("This active slot is occupied. Return its player to the waitlist first.")
        return ActiveSlot.objects.create(team=locked_manager.team, slot_number=slot_number, player=player)

    @staticmethod
    @transaction.atomic
    def return_to_waitlist(manager, player_id):
        locked_manager = LeagueService._assigned_manager(manager)
        player = Player.objects.select_for_update().filter(pk=player_id, team=locked_manager.team).first()
        if not player:
            raise ValidationError("The selected player does not belong to your team.")
        ActiveSlot.objects.filter(player=player).delete()
        return player

    @staticmethod
    @transaction.atomic
    def update_player(manager, player_id, validated_data):
        """Return (player, changes) from one locked read/update operation.

        The HTTP caller records the audit inside its outer transaction, so an
        audit failure also rolls back this update and any active-slot cleanup.
        """
        locked_manager = LeagueService._assigned_manager(manager)
        player = Player.objects.select_for_update().filter(
            pk=player_id, team=locked_manager.team,
        ).first()
        if player is None:
            raise ValidationError("The selected player does not belong to your team.")
        before = edit_snapshot(player)
        allowed = {"first_name", "last_name", "position_id", "jersey_number", "status_id"}
        for field, value in validated_data.items():
            if field not in allowed:
                raise ValidationError("This player field cannot be changed here.")
            setattr(player, field, value)
        player.save()
        return player, edit_changes(before, player)

    @staticmethod
    @transaction.atomic
    def delete_player(manager, player_id):
        locked_manager = LeagueService._assigned_manager(manager)
        player = Player.objects.select_for_update().filter(
            pk=player_id, team=locked_manager.team,
        ).first()
        if player is None:
            raise ValidationError("The selected player does not belong to your team.")
        player.delete()
