"""Administrative read, validation and race outcomes not exercised by CRUD tests."""

from unittest.mock import patch

from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.exceptions import TokenError

from core.models import Announcement, AuditLog, CustomUser, ManagerProfile, Player, Team


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AdministrationAdditionalOutcomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Another-safe-passphrase-2026!"
        cls.admin = CustomUser.objects.create_user(
            username="coverage-operator", email="coverage-operator@example.com",
            password=cls.password, first_name="Coverage", last_name="Operator",
            role=CustomUser.Role.ADMIN, is_staff=True,
        )
        cls.supporter = CustomUser.objects.create_user(
            username="coverage-supporter", email="coverage-supporter@example.com",
            first_name="Selected", last_name="Supporter", phone_number="0400123456",
            avatar_color="#123abc", password=cls.password,
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="coverage-manager", email="coverage-manager@example.com",
            role=CustomUser.Role.MANAGER, password=cls.password,
        )
        cls.manager = ManagerProfile.objects.create(user=cls.manager_user, legacy_manager_id=88001)
        cls.team = Team.objects.create(local_name="Coverage", team_name="Comets", slug="coverage-comets")
        cls.other_team = Team.objects.create(local_name="Other", team_name="Orbits", slug="other-orbits")
        cls.player = Player.objects.create(
            first_name="Included", last_name="Active", position=Player.Position.WING,
            status=Player.Status.ACTIVE, team=cls.team,
        )
        cls.injured = Player.objects.create(
            first_name="Included", last_name="Injured", position=Player.Position.CENTRE,
            status=Player.Status.INJURED, team=cls.other_team,
        )
        cls.draft = Announcement.objects.create(title="Internal draft", body="Draft body", author=cls.admin)
        cls.published = Announcement.objects.create(
            title="Public notice", body="Published body", author=cls.admin,
            status=Announcement.Status.PUBLISHED,
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_login_rejects_account_that_becomes_inactive_before_cookie_issuance(self):
        self.client.force_authenticate(None)

        def deactivate_during_issuance(response, user):
            # Cookie issuance rechecks the account under its own row lock.
            CustomUser.objects.filter(pk=user.pk).update(is_active=False)
            raise TokenError("This account is inactive.")

        with patch("core.api.auth.set_auth_cookies", side_effect=deactivate_during_issuance):
            response = self.client.post(
                "/api/admin/auth/login/",
                {"identifier": self.admin.email, "password": self.password}, format="json",
            )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["detail"], "This account is no longer active.")
        self.assertNotIn("access_token", response.cookies)
        self.assertNotIn("refresh_token", response.cookies)
        self.assertFalse(AuditLog.objects.filter(actor=self.admin, action="ADMIN_LOGIN").exists())

    def test_selected_account_details_include_profile_and_website_admin(self):
        response = self.client.get(f"/api/admin/users/{self.supporter.pk}/")
        self.assertEqual(response.status_code, 200)
        expected = {
            "username": self.supporter.username, "email": self.supporter.email,
            "first_name": "Selected", "last_name": "Supporter", "phone_number": "0400123456",
            "avatar_color": "#123abc", "role": "USER", "is_active": True,
        }
        self.assertEqual({key: response.data[key] for key in expected}, expected)
        missing = self.client.get("/api/admin/users/999999/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.data, {"detail": "Account not found."})
        administrator = self.client.get(f"/api/admin/users/{self.admin.pk}/")
        self.assertEqual(administrator.status_code, 200)
        self.assertEqual(administrator.data["role"], "ADMIN")

    def test_team_detail_reports_current_record_or_a_consistent_not_found_response(self):
        response = self.client.get(f"/api/admin/teams/{self.team.pk}/")
        missing = self.client.get("/api/admin/teams/999999/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.team.pk)
        self.assertEqual(response.data["display_name"], "Coverage Comets")
        self.assertEqual(response.data["status"], "ACTIVE")
        self.assertEqual(response.data["player_count"], 1)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.data, {"detail": "Team not found."})

    def test_assignment_rejects_boolean_missing_fractional_and_malformed_team_ids(self):
        initial_appointments = list(ManagerProfile.objects.values_list("pk", "team_id", "appointed_at"))
        for value in [True, None, 1.5, "1.5", "not-an-id"]:
            with self.subTest(team_id=value):
                response = self.client.post(
                    f"/api/admin/managers/{self.manager.pk}/assignment/",
                    {"action": "assign", "team_id": value}, format="json",
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.data,
                    {
                        "team_id": [
                            "Enter an integer between 1 and 9223372036854775807.",
                        ],
                    },
                )
        self.assertEqual(list(ManagerProfile.objects.values_list("pk", "team_id", "appointed_at")), initial_appointments)
        self.assertFalse(AuditLog.objects.filter(action="ADMIN_MANAGER_ASSIGN").exists())

    def test_concurrent_assignment_integrity_failure_returns_conflict_without_success_audit(self):
        with patch(
            "administration_panel.views.managers.LeagueService.assign_manager_to_team",
            side_effect=IntegrityError("Concurrent appointment won the unique team constraint."),
        ):
            response = self.client.post(
                f"/api/admin/managers/{self.manager.pk}/assignment/",
                {"action": "assign", "team_id": str(self.team.pk)}, format="json",
            )
        self.assertEqual(response.status_code, 409)
        self.assertIn("changed concurrently", response.data["detail"])
        self.manager.refresh_from_db()
        self.assertIsNone(self.manager.team_id)
        self.assertIsNone(self.manager.appointed_at)
        self.assertFalse(AuditLog.objects.filter(action="ADMIN_MANAGER_ASSIGN").exists())

    def test_player_directory_without_filters_or_with_unrecognised_optional_filters_retains_all_players(self):
        expected_ids = {self.player.pk, self.injured.pk}
        for query in ["", "?q=   &team=   &status=UNKNOWN"]:
            with self.subTest(query=query):
                response = self.client.get(f"/api/admin/players/{query}")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["count"], 2)
                self.assertEqual({row["id"] for row in response.data["results"]}, expected_ids)

    def test_announcement_directory_without_a_recognised_status_keeps_both_visibility_states(self):
        for query in ["", "?status=UNKNOWN"]:
            with self.subTest(query=query):
                response = self.client.get(f"/api/admin/announcements/{query}")
                self.assertEqual(response.status_code, 200)
                self.assertEqual({row["id"] for row in response.data["results"]}, {self.draft.pk, self.published.pk})
                self.assertEqual({row["status"] for row in response.data["results"]}, {"DRAFT", "PUBLISHED"})
