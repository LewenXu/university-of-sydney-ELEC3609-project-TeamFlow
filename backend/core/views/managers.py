"""Managers views for the league application."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.errors import validation_error_response
from core.audit import audit, edit_changes, edit_snapshot
from core.models import ManagerProfile, Player, Team
from core.permissions import IsManager
from core.queries import active_slot_queryset, player_directory_queryset, team_queryset
from core.serializers.fields import parse_positive_integer, validate_object_payload
from core.serializers.managers import ManagerSerializer
from core.serializers.players import ManagerPlayerWriteSerializer, PlayerSerializer
from core.serializers.teams import TeamSerializer
from core.services import LeagueService


class ManagerDashboardView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        manager = ManagerProfile.objects.select_related(
            "user",
            "team",
        ).get(user=request.user)
        available = team_queryset(request.user).filter(
            manager_profile__isnull=True,
            status=Team.Status.ACTIVE,
        )
        payload = {
            "manager": ManagerSerializer(
                manager,
                context={"request": request},
            ).data,
            "available_teams": TeamSerializer(
                available,
                many=True,
                context={"request": request},
            ).data,
            "metrics": {
                "players": 0,
                "active": 0,
                "waitlist": 0,
                "open_teams": available.count(),
            },
        }
        if manager.team and manager.team.status == Team.Status.ACTIVE:
            players = manager.team.players.all()
            active = manager.team.active_slots.count()
            payload["metrics"].update(
                players=players.count(),
                active=active,
                waitlist=players.count() - active,
            )
        return Response(payload)


class ManagerTeamAssignmentView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.get(user=request.user)
        action = request.data.get("action")
        try:
            if action == "withdraw":
                old_team = manager.team
                LeagueService.withdraw_manager(manager)
                audit(
                    request,
                    "MANAGER_WITHDRAW",
                    "TEAM",
                    old_team.id if old_team else "",
                )
                return Response({
                    "message": "You have withdrawn from the team.",
                })
            if action == "assign":
                team_id = parse_positive_integer(
                    request.data.get("team_id"),
                    field_name="team_id",
                )
                team = Team.objects.filter(pk=team_id).first()
                if not team:
                    return Response(
                        {"detail": "Team not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )
                LeagueService.assign_manager_to_team(manager, team)
                audit(request, "MANAGER_ASSIGN", "TEAM", team.id)
                return Response({
                    "message": f"You now manage {team}.",
                })
            return Response(
                {"detail": "Unsupported action."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "An appointment changed concurrently. "
                        "Refresh before trying again."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )


class ManagerRosterView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        manager = ManagerProfile.objects.select_related(
            "team",
        ).get(user=request.user)
        if not manager.team or manager.team.status != Team.Status.ACTIVE:
            return Response(
                {"detail": "Choose a team before managing players."},
                status=status.HTTP_409_CONFLICT,
            )
        players = player_directory_queryset().filter(team_id=manager.team_id)
        active_by_slot = {
            slot.slot_number: slot
            for slot in active_slot_queryset().filter(team_id=manager.team_id)
        }
        slots = []
        for number in range(1, 6):
            slot = active_by_slot.get(number)
            slots.append({
                "slot_number": number,
                "player": PlayerSerializer(slot.player).data if slot else None,
            })
        waitlist = [
            player
            for player in players
            if not hasattr(player, "active_slot")
        ]
        return Response({
            "team": TeamSerializer(
                team_queryset(request.user).get(pk=manager.team_id),
                context={"request": request},
            ).data,
            "active_slots": slots,
            "waitlist": PlayerSerializer(waitlist, many=True).data,
            "all_players": PlayerSerializer(players, many=True).data,
        })


class ManagerPlayerCreateView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        serializer = PlayerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        manager = ManagerProfile.objects.get(user=request.user)
        try:
            player = LeagueService.sign_player(
                manager,
                serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        audit(
            request,
            "PLAYER_SIGN",
            "PLAYER",
            player.id,
            team_id=player.team_id,
        )
        return Response(
            PlayerSerializer(player).data,
            status=status.HTTP_201_CREATED,
        )


class ManagerLineupView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.get(user=request.user)

        try:
            player_id = parse_positive_integer(
                request.data.get("player_id"),
                field_name="player_id",
            )
            slot_number = parse_positive_integer(
                request.data.get("slot_number"),
                field_name="slot_number",
                maximum=5,
            )
            slot = LeagueService.assign_active_slot(
                manager,
                player_id,
                slot_number,
            )
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "The lineup changed while this request was being "
                        "processed. Refresh and choose an empty slot."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )

        audit(
            request,
            "LINEUP_ASSIGN",
            "PLAYER",
            slot.player_id,
            slot=slot.slot_number,
        )

        return Response({
            "message": "Active lineup updated.",
            "slot_number": slot.slot_number,
        })


class ManagerReturnWaitlistView(APIView):
    permission_classes = [IsManager]

    def post(self, request, player_id):
        manager = ManagerProfile.objects.get(user=request.user)
        try:
            player = LeagueService.return_to_waitlist(
                manager,
                player_id,
            )
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        audit(request, "PLAYER_WAITLIST", "PLAYER", player.id)
        return Response({
            "message": f"{player} returned to the waitlist.",
        })


class ManagerPlayerDetailView(APIView):
    permission_classes = [IsManager]

    def _player(self, manager, player_id):
        return get_object_or_404(
            player_directory_queryset(), pk=player_id,
            team_id=manager.team_id, team__status=Team.Status.ACTIVE,
        )

    def get(self, request, player_id):
        manager = ManagerProfile.objects.get(user=request.user)
        return Response(PlayerSerializer(self._player(manager, player_id)).data)

    def patch(self, request, player_id):
        manager = ManagerProfile.objects.get(user=request.user)
        serializer = ManagerPlayerWriteSerializer(
            self._player(manager, player_id), data=request.data, partial=True,
        )
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                # Preserve the service's manager/team/player lock order.
                LeagueService._assigned_manager(manager)
                locked_player = Player.objects.select_for_update().get(pk=player_id)
                before = edit_snapshot(locked_player)
                player = LeagueService.update_player(
                    manager, player_id, serializer.validated_data,
                )
                audit(request, "MANAGER_PLAYER_UPDATE", "PLAYER", player.id,
                      team_id=player.team_id, changes=edit_changes(before, player))
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        return Response(PlayerSerializer(player).data)

    def delete(self, request, player_id):
        manager = ManagerProfile.objects.get(user=request.user)
        player = self._player(manager, player_id)
        try:
            with transaction.atomic():
                LeagueService.delete_player(manager, player_id)
                audit(request, "MANAGER_PLAYER_DELETE", "PLAYER", player_id,
                      team_id=player.team_id)
        except DjangoValidationError as exc:
            return validation_error_response(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)
