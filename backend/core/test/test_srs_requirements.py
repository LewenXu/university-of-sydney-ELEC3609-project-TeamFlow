"""Acceptance scenarios from the submitted Assignment 1 SRS.

These assert observable results and unchanged state on rejected operations,
including behaviours which the pre-SRS regression suite previously inverted.
"""
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import (
    ActiveSlot, CustomUser, Favourite, ManagerProfile, Player, PlayerStatus,
    PositionType, Team,
)
from core.services import LeagueService


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SrsAcceptanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.supporter = CustomUser.objects.create_user(
            username="srs-fan", email="srs-fan@example.com", password="Unrelated!phrase274",
            first_name="Jamie", last_name="Taylor", phone_number="0400000000",
        )
        cls.other_fan = CustomUser.objects.create_user(
            username="other-fan", email="other-fan@example.com", password="Unrelated!phrase274",
        )
        cls.admin = CustomUser.objects.create_user(
            username="srs-admin", email="srs-admin@example.com", role=CustomUser.Role.ADMIN,
            is_staff=True, password="Unrelated!phrase274",
        )
        cls.team = Team.objects.create(local_name="North", team_name="Owls", slug="north-owls")
        cls.open_team = Team.objects.create(local_name="South", team_name="Foxes", slug="south-foxes", description="Fast transitions")
        cls.archived = Team.objects.create(local_name="Old", team_name="Club", slug="old-club", status=Team.Status.ARCHIVED)
        cls.manager_user = CustomUser.objects.create_user(
            username="srs-manager", email="srs-manager@example.com", role=CustomUser.Role.MANAGER,
            password="Unrelated!phrase274",
        )
        cls.manager = ManagerProfile.objects.create(user=cls.manager_user, legacy_manager_id=84001, team=cls.team)
        cls.replacement_user = CustomUser.objects.create_user(
            username="new-manager", email="new-manager@example.com", role=CustomUser.Role.MANAGER,
            password="Unrelated!phrase274",
        )
        cls.replacement = ManagerProfile.objects.create(user=cls.replacement_user, legacy_manager_id=84002)
        cls.first = Player.objects.create(first_name="Alex", last_name="Starter", position_id=Player.Position.WING, team=cls.team)
        cls.reserve = Player.objects.create(first_name="Rory", last_name="Reserve", position_id=Player.Position.FORWARD, team=cls.team)
        cls.injured = Player.objects.create(first_name="Ivy", last_name="Injured", position_id=Player.Position.CENTRE, status_id=Player.Status.INJURED, team=cls.team)
        cls.released = Player.objects.create(first_name="Ray", last_name="Released", position_id=Player.Position.FULLBACK, status_id=Player.Status.RELEASED, team=cls.team)
        cls.foreign = Player.objects.create(first_name="Casey", last_name="Foreign", position_id=Player.Position.HALFBACK, team=cls.open_team)
        ActiveSlot.objects.create(team=cls.team, player=cls.first, slot_number=1)

    def setUp(self):
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def lineup_snapshot(self):
        return list(ActiveSlot.objects.order_by("pk").values_list("pk", "team_id", "player_id", "slot_number"))

    def test_pub_01_home_returns_every_active_team_and_excludes_other_states(self):
        for i in range(6):
            Team.objects.create(local_name="Extra", team_name=str(i), slug=f"extra-{i}")
        Team.objects.create(local_name="Hidden", team_name="Inactive", slug="hidden", status=Team.Status.INACTIVE)
        response = self.client.get("/api/home/")
        self.assertEqual({row["id"] for row in response.data["featured_teams"]}, set(Team.objects.filter(status=Team.Status.ACTIVE).values_list("id", flat=True)))
        self.assertGreater(len(response.data["featured_teams"]), 4)

    def test_pub_02_search_trims_matches_all_three_fields_and_empty_returns_all(self):
        for query, expected in (("  oWlS  ", self.team.id), ("  sOuTh ", self.open_team.id), ("TRANSITIONS", self.open_team.id)):
            with self.subTest(query=query):
                response = self.client.get("/api/teams/", {"q": query})
                self.assertEqual([row["id"] for row in response.data], [expected])
        response = self.client.get("/api/teams/", {"q": "   "})
        self.assertEqual({row["id"] for row in response.data}, {self.team.id, self.open_team.id})

    def test_pub_03_active_detail_has_complete_roster_slots_and_no_private_fields(self):
        response = self.client.get("/api/teams/north-owls/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({row["id"] for row in response.data["players"]}, {self.first.id, self.reserve.id, self.injured.id, self.released.id})
        self.assertEqual(response.data["manager"]["legacy_manager_id"], 84001)
        self.assertEqual(response.data["active_slots"][0]["player"]["id"], self.first.id)
        self.assertNotIn("email", response.data["manager"])
        self.assertEqual(self.client.get("/api/teams/old-club/").status_code, 404)
        self.team.status = Team.Status.INACTIVE
        self.team.save()
        self.assertEqual(self.client.get("/api/teams/north-owls/").status_code, 404)

    def test_auth_03_and_sup_favourites_are_supporter_only_and_own_relationships(self):
        for user in (self.manager_user, self.admin):
            self.as_user(user)
            with self.subTest(role=user.role):
                self.assertEqual(self.client.post(f"/api/favourites/{self.team.id}/", {}, format="json").status_code, 403)
                self.assertEqual(self.client.get("/api/favourites/").status_code, 403)
                self.assertEqual(self.client.patch("/api/auth/me/", {"first_name": "Forbidden"}, format="json").status_code, 403)
        self.as_user(self.supporter)
        Favourite.objects.create(user=self.other_fan, team=self.open_team)
        self.client.post(f"/api/favourites/{self.team.id}/", {}, format="json")
        self.assertEqual([row["id"] for row in self.client.get("/api/favourites/").data], [self.team.id])
        self.client.delete(f"/api/favourites/{self.open_team.id}/")
        self.assertTrue(Favourite.objects.filter(user=self.other_fan, team=self.open_team).exists())

    def test_sup_01_02_profile_is_self_only_and_invalid_updates_are_atomic(self):
        self.as_user(self.supporter)
        response = self.client.get("/api/auth/me/", {"user_id": self.other_fan.id})
        self.assertEqual(response.data["id"], self.supporter.id)
        for bad in ({"phone_number": "x" * 25}, {"avatar_color": "#12345"}, {"username": "x" * 151}, {"email": "invalid"}, {"email": self.other_fan.email.upper()}):
            with self.subTest(bad=bad):
                response = self.client.patch("/api/auth/me/", {"first_name": "MustNotSave", **bad}, format="json")
                self.assertEqual(response.status_code, 400)
                self.supporter.refresh_from_db()
                self.assertEqual(self.supporter.first_name, "Jamie")
        response = self.client.patch("/api/auth/me/", {"first_name": "Updated", "last_name": "Fan", "username": "updated-fan", "email": "updated@example.com", "phone_number": "x" * 24, "avatar_color": "#aBc123"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["first_name"], "Updated")

    def test_sup_03_add_is_idempotent_and_rejects_nonactive_new_favourites(self):
        self.as_user(self.supporter)
        for _ in range(2):
            response = self.client.post(f"/api/favourites/{self.team.id}/", {}, format="json")
            self.assertLess(response.status_code, 300)
            self.assertTrue(response.data["is_favourite"])
        self.assertEqual(Favourite.objects.filter(user=self.supporter, team=self.team).count(), 1)
        response = self.client.post(f"/api/favourites/{self.archived.id}/", {}, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertFalse(Favourite.objects.filter(user=self.supporter, team=self.archived).exists())

    def test_sup_04_05_all_favourites_remain_visible_and_removable_in_every_state(self):
        self.as_user(self.supporter)
        for state in (Team.Status.INACTIVE, Team.Status.ARCHIVED):
            with self.subTest(state=state):
                Favourite.objects.get_or_create(user=self.supporter, team=self.open_team)
                self.open_team.status = state
                self.open_team.save()
                response = self.client.get("/api/favourites/")
                self.assertEqual(response.data[0]["status"], state.name)
                removed = self.client.delete(f"/api/favourites/{self.open_team.id}/")
                self.assertLess(removed.status_code, 300)
                again = self.client.delete(f"/api/favourites/{self.open_team.id}/")
                self.assertLess(again.status_code, 300)
                self.assertTrue(Team.objects.filter(pk=self.open_team.pk).exists())
                self.assertTrue(CustomUser.objects.filter(pk=self.supporter.pk).exists())
                self.assertEqual(self.client.get("/api/favourites/").data, [])

    def test_mgr_01_claim_rejects_current_appointment_then_allows_after_withdrawal(self):
        self.as_user(self.manager_user)
        original_time = self.manager.appointed_at
        response = self.client.post("/api/manager/team/", {"action": "assign", "team_id": self.open_team.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.manager.refresh_from_db()
        self.assertEqual((self.manager.team_id, self.manager.appointed_at), (self.team.id, original_time))
        self.client.post("/api/manager/team/", {"action": "withdraw"}, format="json")
        response = self.client.post("/api/manager/team/", {"action": "assign", "team_id": self.open_team.id}, format="json")
        self.assertEqual(response.status_code, 200)
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.team_id, self.open_team.id)
        self.assertIsNotNone(self.manager.appointed_at)

    def test_mgr_02_adm_07_status_change_clears_assignment_and_preserves_records(self):
        self.as_user(self.admin)
        for state in ("INACTIVE", "ARCHIVED"):
            with self.subTest(state=state):
                self.team.status = Team.Status.ACTIVE
                self.team.save()
                self.manager.team = self.team
                self.manager.save()
                response = self.client.patch(f"/api/admin/teams/{self.team.id}/", {"status": state}, format="json")
                self.assertEqual(response.status_code, 200)
                self.manager.refresh_from_db()
                self.assertIsNone(self.manager.team_id)
                self.assertIsNone(self.manager.appointed_at)
                self.assertTrue(CustomUser.objects.filter(pk=self.manager_user.id).exists())
                self.assertTrue(Team.objects.filter(pk=self.team.id).exists())

    def test_mgr_03_06_full_roster_waitlist_and_return_preserve_team_membership(self):
        self.as_user(self.manager_user)
        response = self.client.get("/api/manager/roster/")
        self.assertEqual({row["id"] for row in response.data["all_players"]}, {self.first.id, self.reserve.id, self.injured.id, self.released.id})
        self.assertEqual({row["id"] for row in response.data["waitlist"]}, {self.reserve.id, self.injured.id, self.released.id})
        self.assertEqual(len(response.data["active_slots"]), 5)
        response = self.client.post(f"/api/manager/players/{self.first.id}/waitlist/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.first.refresh_from_db()
        self.assertEqual(self.first.team_id, self.team.id)
        self.assertFalse(ActiveSlot.objects.filter(player=self.first).exists())
        self.assertIn(self.first.id, {row["id"] for row in self.client.get("/api/manager/roster/").data["waitlist"]})
        self.team.status = Team.Status.INACTIVE
        self.team.save()
        self.assertEqual(self.client.get("/api/manager/roster/").status_code, 409)

    def test_mgr_04_manager_created_player_is_always_active_and_bad_data_creates_nothing(self):
        self.as_user(self.manager_user)
        base = {"first_name": "New", "last_name": "Signing", "position": "Wing", "jersey_number": 99}
        for bad in ({"first_name": ""}, {"last_name": "x" * 81}, {"position": "Goalkeeper"}, {"jersey_number": 0}, {"jersey_number": 100}, {"jersey_number": 1.5}):
            with self.subTest(bad=bad):
                before = Player.objects.count()
                response = self.client.post("/api/manager/players/", {**base, **bad}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(Player.objects.count(), before)
        response = self.client.post("/api/manager/players/", {**base, "status": "INJURED"}, format="json")
        if response.status_code == 201:
            player = Player.objects.get(pk=response.data["id"])
            self.assertEqual(player.status_id, Player.Status.ACTIVE)
        else:
            self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/manager/players/", base, format="json")
        self.assertEqual(response.status_code, 201)
        player = Player.objects.get(pk=response.data["id"])
        self.assertEqual((player.team_id, player.status_id, player.jersey_number), (self.team.id, Player.Status.ACTIVE, 99))

    def test_mgr_05_conflicts_and_invalid_allocations_leave_entire_lineup_unchanged(self):
        self.as_user(self.manager_user)
        snapshot = self.lineup_snapshot()
        requests = ((self.reserve.id, 1), (self.first.id, 2), (self.foreign.id, 2), (self.injured.id, 2), (self.reserve.id, 0), (self.reserve.id, 6), (self.reserve.id, 1.9), (self.reserve.id, True), ("invalid", 2))
        for player_id, slot_number in requests:
            with self.subTest(player_id=player_id, slot_number=slot_number):
                response = self.client.post("/api/manager/lineup/", {"player_id": player_id, "slot_number": slot_number}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.lineup_snapshot(), snapshot)
        response = self.client.post("/api/manager/lineup/", {"player_id": self.reserve.id, "slot_number": 5}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ActiveSlot.objects.get(player=self.reserve).slot_number, 5)
        self.assertEqual(ActiveSlot.objects.get(player=self.first).slot_number, 1)

    def test_adm_02_03_account_detail_edit_validation_and_no_superuser_changes(self):
        self.as_user(self.admin)
        response = self.client.get(f"/api/admin/users/{self.supporter.id}/")
        self.assertEqual(response.status_code, 200)
        for field in ("username", "email", "first_name", "last_name", "phone_number", "avatar_color", "role", "is_active"):
            self.assertIn(field, response.data)
        for bad in ({"first_name": "x" * 151}, {"phone_number": "x" * 25}, {"avatar_color": "#12345z"}):
            with self.subTest(bad=bad):
                response = self.client.patch(f"/api/admin/users/{self.supporter.id}/", {"last_name": "MustNotSave", **bad}, format="json")
                self.assertEqual(response.status_code, 400)
                self.supporter.refresh_from_db()
                self.assertEqual(self.supporter.last_name, "Taylor")
        response = self.client.patch(f"/api/admin/users/{self.supporter.id}/", {"first_name": "x" * 150, "phone_number": "x" * 24, "avatar_color": "#abcdef", "role": "ADMIN", "is_superuser": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.supporter.refresh_from_db()
        self.assertEqual(self.supporter.role, CustomUser.Role.ADMIN)
        self.assertTrue(self.supporter.is_staff)
        self.assertFalse(self.supporter.is_superuser)
        self.assertEqual(len(self.supporter.first_name), 150)

    def test_adm_04_deactivation_preserves_account_and_reactivation_restores_login(self):
        self.as_user(self.admin)
        url = f"/api/admin/users/{self.supporter.id}/"
        self.assertEqual(self.client.patch(url, {"is_active": False}, format="json").status_code, 200)
        anonymous = APIClient()
        payload = {"identifier": self.supporter.email, "password": "Unrelated!phrase274"}
        self.assertEqual(anonymous.post("/api/auth/login/", payload, format="json").status_code, 403)
        self.assertTrue(CustomUser.objects.filter(pk=self.supporter.id).exists())
        self.client.patch(url, {"is_active": True}, format="json")
        self.assertEqual(anonymous.post("/api/auth/login/", payload, format="json").status_code, 200)

    def test_adm_05_06_team_validation_boundaries_unique_slug_and_atomic_invalid_edit(self):
        self.as_user(self.admin)
        base = {"local_name": "Created", "team_name": "Team", "accent_color": "#123456", "status": "ACTIVE", "founded_year": 1800}
        for bad in ({"local_name": ""}, {"team_name": "x" * 81}, {"accent_color": "#12345"}, {"status": "UNKNOWN"}, {"founded_year": 1799}, {"founded_year": 2101}, {"founded_year": 1900.5}):
            with self.subTest(bad=bad):
                before = Team.objects.count()
                response = self.client.post("/api/admin/teams/", {**base, **bad}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(Team.objects.count(), before)
        for omitted in ("status", "accent_color"):
            payload = base.copy()
            del payload[omitted]
            self.assertEqual(self.client.post("/api/admin/teams/", payload, format="json").status_code, 400)
        created = self.client.post("/api/admin/teams/", base, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["slug"], "created-team")
        duplicate = self.client.post("/api/admin/teams/", base, format="json")
        self.assertEqual(duplicate.status_code, 400)
        collision = self.client.post("/api/admin/teams/", {**base, "local_name": "Created-"}, format="json")
        self.assertEqual(collision.status_code, 201)
        self.assertEqual(collision.data["slug"], "created-team-2")
        bad = self.client.patch(f"/api/admin/teams/{self.team.id}/", {"description": "MustNotSave", "founded_year": 2101}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.team.refresh_from_db()
        self.assertEqual(self.team.description, "")
        good = self.client.patch(f"/api/admin/teams/{self.team.id}/", {"local_name": "Updated", "team_name": "Club", "description": "Updated details", "founded_year": 2100, "accent_color": "#abcdef", "status": "ARCHIVED"}, format="json")
        self.assertEqual(good.status_code, 200)
        self.assertEqual(good.data["founded_year"], 2100)

    def test_adm_08_assignment_rejects_inactive_assigned_and_nonactive_target(self):
        self.as_user(self.admin)
        url = f"/api/admin/managers/{self.replacement.id}/assignment/"
        self.replacement_user.is_active = False
        self.replacement_user.save()
        self.assertEqual(self.client.post(url, {"action": "assign", "team_id": self.open_team.id}, format="json").status_code, 400)
        self.replacement_user.is_active = True
        self.replacement_user.save()
        for team_id in (self.team.id, self.archived.id):
            self.assertEqual(self.client.post(url, {"action": "assign", "team_id": team_id}, format="json").status_code, 400)
        self.replacement.refresh_from_db()
        self.assertIsNone(self.replacement.team_id)
        self.assertEqual(self.client.post(url, {"action": "assign", "team_id": self.open_team.id}, format="json").status_code, 200)
        self.assertEqual(self.client.post(url, {"action": "assign", "team_id": self.open_team.id}, format="json").status_code, 400)

    def test_adm_09_replacement_is_atomic_and_rolls_back_if_new_save_fails(self):
        self.as_user(self.admin)
        original_time = self.manager.appointed_at
        original_save = ManagerProfile.save
        def fail_new(instance, *args, **kwargs):
            if instance.pk == self.replacement.pk:
                raise ValidationError("Simulated replacement failure")
            return original_save(instance, *args, **kwargs)
        url = f"/api/admin/managers/{self.replacement.id}/assignment/"
        with patch.object(ManagerProfile, "save", fail_new):
            response = self.client.post(url, {"action": "replace", "team_id": self.team.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.manager.refresh_from_db()
        self.replacement.refresh_from_db()
        self.assertEqual((self.manager.team_id, self.manager.appointed_at), (self.team.id, original_time))
        self.assertIsNone(self.replacement.team_id)
        response = self.client.post(url, {"action": "replace", "team_id": self.team.id}, format="json")
        self.assertEqual(response.status_code, 200)
        self.manager.refresh_from_db()
        self.replacement.refresh_from_db()
        self.assertIsNone(self.manager.team_id)
        self.assertIsNone(self.manager.appointed_at)
        self.assertEqual(self.replacement.team_id, self.team.id)
        self.assertIsNotNone(self.replacement.appointed_at)

    def test_adm_10_withdraw_preserves_manager_team_players_and_clears_time(self):
        self.as_user(self.admin)
        response = self.client.post(f"/api/admin/managers/{self.manager.id}/assignment/", {"action": "withdraw"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.manager.refresh_from_db()
        self.assertIsNone(self.manager.team_id)
        self.assertIsNone(self.manager.appointed_at)
        self.assertTrue(Team.objects.filter(pk=self.team.id).exists())
        self.assertTrue(CustomUser.objects.filter(pk=self.manager_user.id).exists())
        self.assertEqual(Player.objects.filter(team=self.team).count(), 4)

    def test_data_model_fixed_reference_rows_protected_keys_and_sql_constraints(self):
        self.assertEqual(list(PositionType.objects.values_list("id", "label")), list(Player.Position.choices))
        self.assertEqual(list(PlayerStatus.objects.values_list("id", "label")), list(Player.Status.choices))
        self.assertEqual(CustomUser._meta.get_field("role").get_internal_type(), "SmallIntegerField")
        self.assertEqual(Team._meta.get_field("status").get_internal_type(), "SmallIntegerField")
        with self.assertRaises(ProtectedError), transaction.atomic():
            PositionType.objects.get(pk=self.first.position_id).delete()
        with self.assertRaises(ProtectedError), transaction.atomic():
            PlayerStatus.objects.get(pk=Player.Status.ACTIVE).delete()
        with self.assertRaises(ProtectedError), transaction.atomic():
            PlayerStatus.objects.get(pk=Player.Status.SUSPENDED).delete()
        cases = (
            (ActiveSlot.objects.filter(player=self.first), {"slot_number": 6}),
            (Player.objects.filter(pk=self.first.pk), {"jersey_number": 100}),
            (Team.objects.filter(pk=self.team.pk), {"founded_year": 1799}),
            (Team.objects.filter(pk=self.team.pk), {"status": 9}),
            (CustomUser.objects.filter(pk=self.supporter.pk), {"role": 9}),
            (ManagerProfile.objects.filter(pk=self.manager.pk), {"appointed_at": None}),
            (PositionType.objects.filter(pk=1), {"label": "Wrong meaning"}),
        )
        for queryset, fields in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    queryset.update(**fields)

    def test_data_model_player_state_and_team_changes_atomically_remove_incompatible_slots(self):
        self.first.status_id = Player.Status.INJURED
        self.first.save()
        self.assertFalse(ActiveSlot.objects.filter(player=self.first).exists())
        self.first.status_id = Player.Status.ACTIVE
        self.first.save()
        ActiveSlot.objects.create(team=self.team, player=self.first, slot_number=1)
        Player.objects.filter(pk=self.first.pk).update(team=self.open_team)
        self.assertFalse(ActiveSlot.objects.filter(player=self.first).exists())
        self.first.refresh_from_db()
        self.assertEqual(self.first.team_id, self.open_team.id)

    def test_data_model_player_change_rolls_back_when_slot_cleanup_fails(self):
        with patch("core.models.ActiveSlot.objects.filter") as mocked:
            mocked.return_value.exclude.return_value.delete.side_effect = RuntimeError("Cleanup unavailable")
            with self.assertRaises(RuntimeError):
                self.first.status_id = Player.Status.INJURED
                self.first.save()
        self.first.refresh_from_db()
        self.assertEqual(self.first.status_id, Player.Status.ACTIVE)
        self.assertTrue(ActiveSlot.objects.filter(player=self.first).exists())

    def test_data_model_team_delete_keeps_free_agents_and_clears_appointment_pair(self):
        team_id = self.team.pk
        Team.objects.filter(pk=team_id).delete()
        self.manager.refresh_from_db()
        self.first.refresh_from_db()
        self.assertIsNone(self.manager.team_id)
        self.assertIsNone(self.manager.appointed_at)
        self.assertIsNone(self.first.team_id)
        self.assertEqual(Player.objects.filter(pk__in=[self.first.id, self.reserve.id, self.injured.id, self.released.id]).count(), 4)
        self.assertFalse(ActiveSlot.objects.filter(team_id=team_id).exists())
