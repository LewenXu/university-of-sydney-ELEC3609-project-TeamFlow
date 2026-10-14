"""Domain failure, input boundary and display contracts beyond the SRS flows."""

from copy import copy
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from core.models import (
    ActiveSlot, Announcement, AuditLog, CustomUser, ExternalApiSnapshot,
    ManagerProfile, Player, PlayerStatus, Team,
)
from core.serializers import (
    AdminUserCreateSerializer, RegisterSerializer, TeamWriteSerializer,
    UserSerializer,
)
from core.services import LeagueService


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DomainBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.fan = CustomUser.objects.create_user(
            username="boundary-fan", email="boundary-fan@example.com",
            password="Unrelated!phrase274", first_name="Jamie", last_name="Taylor",
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="boundary-manager", email="boundary-manager@example.com",
            role=CustomUser.Role.MANAGER, password="Unrelated!phrase274",
        )
        cls.incoming_user = CustomUser.objects.create_user(
            username="boundary-incoming", email="boundary-incoming@example.com",
            role=CustomUser.Role.MANAGER, password="Unrelated!phrase274",
        )
        cls.team = Team.objects.create(local_name="Boundary", team_name="Owls", slug="boundary-owls")
        cls.open_team = Team.objects.create(local_name="Open", team_name="Falcons", slug="open-falcons")
        cls.inactive_team = Team.objects.create(local_name="Old", team_name="Owls", slug="old-owls", status=Team.Status.INACTIVE)
        cls.manager = ManagerProfile.objects.create(user=cls.manager_user, legacy_manager_id=79001, team=cls.team)
        cls.incoming = ManagerProfile.objects.create(user=cls.incoming_user, legacy_manager_id=79002)
        cls.player = Player.objects.create(first_name="Alex", last_name="Starter", position_id=Player.Position.WING, team=cls.team)
        cls.foreign = Player.objects.create(first_name="Casey", last_name="Foreign", position_id=Player.Position.CENTRE, team=cls.open_team)
        cls.injured = Player.objects.create(first_name="Ivy", last_name="Injured", position_id=Player.Position.FORWARD, status_id=Player.Status.INJURED, team=cls.team)
        cls.slot = ActiveSlot.objects.create(team=cls.team, player=cls.player, slot_number=1)

    def appointment_snapshot(self):
        return list(ManagerProfile.objects.order_by("pk").values_list("pk", "user_id", "team_id", "appointed_at"))

    def test_role_change_cannot_orphan_an_existing_manager_profile(self):
        self.manager_user.role = CustomUser.Role.USER
        with self.assertRaisesMessage(ValidationError, "profile must be removed"):
            self.manager_user.save(update_fields=["role"])
        self.manager_user.refresh_from_db()
        self.assertEqual(self.manager_user.role, CustomUser.Role.MANAGER)
        self.assertTrue(ManagerProfile.objects.filter(user=self.manager_user, team=self.team).exists())

    def test_supporter_cannot_acquire_a_manager_profile_through_the_model(self):
        with self.assertRaisesMessage(ValidationError, "Only manager accounts"):
            ManagerProfile.objects.create(user=self.fan, legacy_manager_id=79003)
        self.assertFalse(ManagerProfile.objects.filter(user=self.fan).exists())

    def test_active_slot_model_rejects_cross_team_and_injured_players(self):
        for player, message in [(self.foreign, "same team"), (self.injured, "Only active players")]:
            with self.subTest(player=player.pk):
                with self.assertRaisesMessage(ValidationError, message):
                    ActiveSlot.objects.create(team=self.team, player=player, slot_number=2)
                self.assertEqual(list(self.team.active_slots.values_list("player_id", flat=True)), [self.player.pk])

    def test_domain_display_and_legacy_date_alias_are_readable(self):
        self.assertEqual(str(self.manager), f"{self.manager_user.username} (#79001)")
        self.assertEqual(str(PlayerStatus.objects.get(pk=Player.Status.INJURED)), "Injured")
        self.assertEqual(self.player.joined_at, self.player.created_at)
        self.assertIn(str(self.team), str(self.slot))
        self.assertIn(str(self.player), str(self.slot))
        self.assertEqual(str(Announcement(title="League operations")), "League operations")
        self.assertEqual(str(AuditLog(actor=self.fan, action="UPDATE", entity_type="TEAM", entity_id="7")), "Jamie Taylor: UPDATE TEAM 7")
        self.assertEqual(str(AuditLog(action="REFRESH", entity_type="WEATHER")), "System: REFRESH WEATHER")
        self.assertEqual(str(ExternalApiSnapshot(provider="weather", cache_key="sydney")), "weather:sydney")

    def test_boolean_enum_code_is_rejected_without_creating_a_team(self):
        serializer = TeamWriteSerializer(data={"local_name": "Boolean", "team_name": "State", "status": True, "accent_color": "#112233"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("status", serializer.errors)
        self.assertFalse(Team.objects.filter(local_name="Boolean").exists())

    def test_new_user_field_validation_does_not_exclude_an_unrelated_account(self):
        serializer = UserSerializer(data={"username": "brand-new", "email": "brand-new@example.com"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["username"], "brand-new")
        self.assertEqual(serializer.validated_data["email"], "brand-new@example.com")

    def test_registration_rejects_case_variants_of_existing_identifiers(self):
        base = {"username": "another-fan", "email": "another-fan@example.com", "first_name": "Rory", "last_name": "Singh", "password": "Unrelated!phrase274", "password_confirm": "Unrelated!phrase274"}
        for field, duplicate in [("email", "BOUNDARY-FAN@EXAMPLE.COM"), ("username", "BOUNDARY-FAN")]:
            with self.subTest(field=field):
                serializer = RegisterSerializer(data={**base, field: duplicate})
                self.assertFalse(serializer.is_valid())
                self.assertIn(field, serializer.errors)
                self.assertEqual(CustomUser.objects.count(), 3)

    def test_admin_creation_rejects_case_variant_username_before_writing(self):
        serializer = AdminUserCreateSerializer(data={"username": "BOUNDARY-FAN", "email": "different@example.com", "role": "USER", "password": "Unrelated!phrase274", "password_confirm": "Unrelated!phrase274"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("username", serializer.errors)
        self.assertFalse(CustomUser.objects.filter(email="different@example.com").exists())

    def test_regenerating_own_slug_does_not_treat_it_as_a_collision(self):
        serializer = TeamWriteSerializer(self.open_team, data={"slug": ""}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        team = serializer.save()
        self.assertEqual(team.slug, "open-falcons")
        self.assertEqual(team.pk, self.open_team.pk)

    def test_invalid_replacement_requests_leave_both_appointments_unchanged(self):
        cases = [
            (self.incoming, self.inactive_team, "Only active teams"),
            (self.manager, self.team, "must be unassigned"),
            (self.incoming, self.open_team, "no manager to replace"),
        ]
        for manager, team, message in cases:
            with self.subTest(manager=manager.pk, team=team.pk):
                before = self.appointment_snapshot()
                with self.assertRaisesMessage(ValidationError, message):
                    LeagueService.replace_team_manager(manager, team)
                self.assertEqual(self.appointment_snapshot(), before)

    def test_assignment_rechecks_stale_unassigned_snapshot_after_locking(self):
        # Fault-inject a stale eligibility read: a competing writer has already
        # assigned the actual profile. The locked database state must win.
        stale = copy(self.manager)
        stale.team_id = None
        before = self.appointment_snapshot()
        with patch.object(LeagueService, "_eligible_manager", return_value=stale):
            with self.assertRaisesMessage(ValidationError, "already has a team"):
                LeagueService.assign_manager_to_team(self.manager, self.open_team)
        self.assertEqual(self.appointment_snapshot(), before)

    def test_roster_mutation_rechecks_stale_team_snapshot_after_locking(self):
        stale = copy(self.manager)
        stale.team_id = self.open_team.pk
        before = self.appointment_snapshot()
        with patch.object(LeagueService, "_eligible_manager", return_value=stale):
            with self.assertRaisesMessage(ValidationError, "appointment changed"):
                LeagueService.return_to_waitlist(self.manager, self.foreign.pk)
        self.assertEqual(self.appointment_snapshot(), before)
        self.assertTrue(ActiveSlot.objects.filter(pk=self.slot.pk, player=self.player).exists())
