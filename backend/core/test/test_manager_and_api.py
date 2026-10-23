from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import ActiveSlot, Announcement, AuditLog, CustomUser, Favourite, ManagerProfile, Player, Team
from core.services import LeagueService


FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class CoreApiAndManagerFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.supporter = CustomUser.objects.create_user(
            username="api-fan", email="api-fan@example.com", password="Valid-passphrase-2026!"
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="api-manager",
            email="api-manager@example.com",
            password="Valid-passphrase-2026!",
            role=CustomUser.Role.MANAGER,
        )
        cls.team = Team.objects.create(
            local_name="Alpha", team_name="Owls", slug="alpha-owls", description="Fast transitions"
        )
        cls.manager = ManagerProfile.objects.create(
            user=cls.manager_user, legacy_manager_id=10001, team=cls.team
        )
        cls.open_team = Team.objects.create(
            local_name="Bravo", team_name="Bears", slug="bravo-bears"
        )
        cls.occupied_team = Team.objects.create(
            local_name="Charlie", team_name="Cats", slug="charlie-cats"
        )
        cls.other_manager_user = CustomUser.objects.create_user(
            username="other-manager",
            email="other-manager@example.com",
            password="Valid-passphrase-2026!",
            role=CustomUser.Role.MANAGER,
        )
        cls.other_manager = ManagerProfile.objects.create(
            user=cls.other_manager_user, legacy_manager_id=10002, team=cls.occupied_team
        )
        cls.inactive_team = Team.objects.create(
            local_name="Delta", team_name="Dogs", slug="delta-dogs", status=Team.Status.ARCHIVED
        )
        cls.active_one = Player.objects.create(
            first_name="Alice", last_name="Active", position=Player.Position.WING,
            jersey_number=1, team=cls.team,
        )
        cls.active_two = Player.objects.create(
            first_name="Aaron", last_name="Reserve", position=Player.Position.CENTRE,
            jersey_number=2, team=cls.team,
        )
        cls.injured = Player.objects.create(
            first_name="Ivy", last_name="Injured", position=Player.Position.FORWARD,
            jersey_number=3, team=cls.team, status=Player.Status.INJURED,
        )
        cls.released = Player.objects.create(
            first_name="Rita", last_name="Released", position=Player.Position.FULLBACK,
            jersey_number=4, team=cls.team, status=Player.Status.RELEASED,
        )
        cls.foreign_player = Player.objects.create(
            first_name="Frank", last_name="Foreign", position=Player.Position.HALFBACK,
            jersey_number=5, team=cls.open_team,
        )
        cls.free_agent = Player.objects.create(
            first_name="Free", last_name="Agent", position=Player.Position.WING,
            jersey_number=6,
        )
        ActiveSlot.objects.create(team=cls.team, slot_number=1, player=cls.active_one)
        ActiveSlot.objects.create(team=cls.team, slot_number=2, player=cls.active_two)
        Announcement.objects.create(
            title="Published", body="Visible", status=Announcement.Status.PUBLISHED
        )
        Announcement.objects.create(title="Draft", body="Hidden", status=Announcement.Status.DRAFT)

    def setUp(self):
        self.client = APIClient()

    def authenticate(self, user=None):
        self.client.force_authenticate(user or self.manager_user)

    def test_public_directory_detail_announcements_and_health_branches(self):
        health = self.client.get("/api/health/")
        home = self.client.get("/api/home/")
        matched = self.client.get("/api/teams/?q=transitions")
        detail = self.client.get("/api/teams/alpha-owls/")
        missing = self.client.get("/api/teams/not-present/")
        announcements = self.client.get("/api/announcements/")

        self.assertEqual(health.data["database"], "connected")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.data["stats"]["teams"], 3)
        self.assertEqual(len(matched.data), 1)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual([row["title"] for row in announcements.data], ["Published"])

    def test_favourite_list_add_remove_and_missing_team(self):
        self.authenticate(self.supporter)
        added = self.client.post(f"/api/favourites/{self.team.id}/", {}, format="json")
        listed = self.client.get("/api/favourites/")
        removed = self.client.delete(f"/api/favourites/{self.team.id}/")
        missing = self.client.post("/api/favourites/999999/", {}, format="json")

        self.assertTrue(added.data["is_favourite"])
        self.assertEqual(listed.data[0]["id"], self.team.id)
        self.assertFalse(removed.data["is_favourite"])
        self.assertEqual(missing.status_code, 404)
        self.assertFalse(Favourite.objects.filter(user=self.supporter).exists())

    def test_manager_permissions_reject_anonymous_supporter_and_profileless_manager(self):
        self.assertEqual(self.client.get("/api/manager/dashboard/").status_code, 401)
        self.authenticate(self.supporter)
        self.assertEqual(self.client.get("/api/manager/dashboard/").status_code, 403)

        profileless = CustomUser.objects.create_user(
            username="profileless",
            email="profileless@example.com",
            password="Valid-passphrase-2026!",
            role=CustomUser.Role.MANAGER,
        )
        self.authenticate(profileless)
        self.assertEqual(self.client.get("/api/manager/dashboard/").status_code, 403)

    def test_dashboard_reports_assigned_and_unassigned_manager_metrics(self):
        self.authenticate()
        assigned = self.client.get("/api/manager/dashboard/")
        self.assertEqual(assigned.data["metrics"]["players"], 4)
        self.assertEqual(assigned.data["metrics"]["active"], 2)

        self.manager.team = None
        self.manager.save(update_fields=["team"])
        unassigned = self.client.get("/api/manager/dashboard/")
        self.assertEqual(unassigned.data["metrics"]["players"], 0)
        self.assertGreaterEqual(unassigned.data["metrics"]["open_teams"], 1)

    def test_manager_team_assignment_all_success_and_error_paths(self):
        self.authenticate()
        unsupported = self.client.post("/api/manager/team/", {"action": "rename"}, format="json")
        missing = self.client.post(
            "/api/manager/team/", {"action": "assign", "team_id": 999999}, format="json"
        )
        inactive = self.client.post(
            "/api/manager/team/", {"action": "assign", "team_id": self.inactive_team.id}, format="json"
        )
        occupied = self.client.post(
            "/api/manager/team/", {"action": "assign", "team_id": self.occupied_team.id}, format="json"
        )
        assigned = self.client.post(
            "/api/manager/team/", {"action": "assign", "team_id": self.open_team.id}, format="json"
        )
        withdrawn = self.client.post("/api/manager/team/", {"action": "withdraw"}, format="json")
        withdrawn_again = self.client.post("/api/manager/team/", {"action": "withdraw"}, format="json")

        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(inactive.status_code, 400)
        self.assertEqual(occupied.status_code, 400)
        self.assertEqual(assigned.status_code, 400)
        self.assertEqual(withdrawn.status_code, 200)
        self.assertEqual(withdrawn_again.status_code, 200)
        accepted = self.client.post(
            "/api/manager/team/", {"action": "assign", "team_id": self.open_team.id}, format="json"
        )
        self.assertEqual(accepted.status_code, 200)

    def test_roster_includes_released_players_and_teamless_state_conflicts(self):
        self.authenticate()
        roster = self.client.get("/api/manager/roster/")
        all_ids = {row["id"] for row in roster.data["all_players"]}
        self.assertIn(self.released.id, all_ids)
        self.assertIn(self.released.id, {row["id"] for row in roster.data["waitlist"]})
        self.assertEqual(len(roster.data["active_slots"]), 5)
        self.assertIsNone(roster.data["active_slots"][4]["player"])

        self.manager.team = None
        self.manager.save(update_fields=["team"])
        self.assertEqual(self.client.get("/api/manager/roster/").status_code, 409)

    def test_manager_can_sign_only_for_an_active_assigned_team(self):
        self.authenticate()
        payload = {
            "first_name": "New", "last_name": "Signing", "position": "Wing",
            "jersey_number": 22,
        }
        created = self.client.post("/api/manager/players/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(Player.objects.get(pk=created.data["id"]).team, self.team)

        self.manager.team = None
        self.manager.save(update_fields=["team"])
        no_team = self.client.post("/api/manager/players/", payload, format="json")
        self.assertEqual(no_team.status_code, 400)

        ManagerProfile.objects.filter(pk=self.manager.pk).update(team=self.inactive_team, appointed_at=timezone.now())
        archived = self.client.post("/api/manager/players/", payload, format="json")
        self.assertEqual(archived.status_code, 400)

    def test_lineup_validates_integers_slot_team_ownership_status_and_team_state(self):
        self.authenticate()
        non_integer = self.client.post(
            "/api/manager/lineup/", {"player_id": "abc", "slot_number": 1}, format="json"
        )
        bad_slot = self.client.post(
            "/api/manager/lineup/", {"player_id": self.active_one.id, "slot_number": 9}, format="json"
        )
        foreign = self.client.post(
            "/api/manager/lineup/", {"player_id": self.foreign_player.id, "slot_number": 3}, format="json"
        )
        injured = self.client.post(
            "/api/manager/lineup/", {"player_id": self.injured.id, "slot_number": 3}, format="json"
        )
        replaced = self.client.post(
            "/api/manager/lineup/", {"player_id": self.active_one.id, "slot_number": 2}, format="json"
        )

        self.assertEqual(non_integer.status_code, 400)
        self.assertEqual(bad_slot.status_code, 400)
        self.assertEqual(foreign.status_code, 400)
        self.assertEqual(injured.status_code, 400)
        self.assertEqual(replaced.status_code, 400)
        self.assertEqual(ActiveSlot.objects.get(team=self.team, slot_number=1).player, self.active_one)
        self.assertEqual(ActiveSlot.objects.get(team=self.team, slot_number=2).player, self.active_two)

        self.manager.team = None
        self.manager.save(update_fields=["team"])
        no_team = self.client.post(
            "/api/manager/lineup/", {"player_id": self.free_agent.id, "slot_number": 1}, format="json"
        )
        self.assertEqual(no_team.status_code, 400)

        ManagerProfile.objects.filter(pk=self.manager.pk).update(team=self.inactive_team, appointed_at=timezone.now())
        archived_player = Player.objects.create(
            first_name="Archive", last_name="Player", position=Player.Position.WING, team=self.inactive_team
        )
        archived = self.client.post(
            "/api/manager/lineup/", {"player_id": archived_player.id, "slot_number": 1}, format="json"
        )
        self.assertEqual(archived.status_code, 400)

    def test_return_waitlist_success_foreign_and_teamless_regression(self):
        self.authenticate()
        success = self.client.post(
            f"/api/manager/players/{self.active_one.id}/waitlist/", {}, format="json"
        )
        foreign = self.client.post(
            f"/api/manager/players/{self.foreign_player.id}/waitlist/", {}, format="json"
        )
        self.assertEqual(success.status_code, 200)
        self.assertEqual(foreign.status_code, 400)
        self.assertFalse(ActiveSlot.objects.filter(player=self.active_one).exists())

        self.manager.team = None
        self.manager.save(update_fields=["team"])
        free_agent = self.client.post(
            f"/api/manager/players/{self.free_agent.id}/waitlist/", {}, format="json"
        )
        self.assertEqual(free_agent.status_code, 400)

    @patch("core.views.managers.LeagueService.withdraw_manager")
    def test_validation_dictionary_is_returned_without_server_error(self, mocked_withdraw):
        mocked_withdraw.side_effect = ValidationError({"team": ["Cannot withdraw now."]})
        self.authenticate()
        response = self.client.post("/api/manager/team/", {"action": "withdraw"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("team", response.data)

    def test_profile_update_rejects_case_insensitive_email_and_username_duplicates(self):
        self.authenticate(self.supporter)
        duplicate_email = self.client.patch(
            "/api/auth/me/", {"email": self.manager_user.email.upper()}, format="json"
        )
        duplicate_username = self.client.patch(
            "/api/auth/me/", {"username": self.manager_user.username.upper()}, format="json"
        )
        self.assertEqual(duplicate_email.status_code, 400)
        self.assertEqual(duplicate_username.status_code, 400)

    def test_service_objects_remain_transactionally_consistent(self):
        with self.assertRaises(ValidationError):
            LeagueService.assign_manager_to_team(self.manager, self.open_team)
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.team, self.team)
        withdrawn = LeagueService.withdraw_manager(self.manager)
        self.assertIsNone(withdrawn.team)
        self.assertIsNone(withdrawn.appointed_at)
        appointed = LeagueService.assign_manager_to_team(withdrawn, self.open_team)
        self.assertEqual(appointed.team, self.open_team)
        self.assertIsNotNone(appointed.appointed_at)
