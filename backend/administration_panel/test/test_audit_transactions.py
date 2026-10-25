"""Privileged mutations and their audit evidence commit or roll back together."""

from unittest.mock import patch

from django.db import IntegrityError
from django.test import TestCase, override_settings
from rest_framework.response import Response
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from core.auth_utils import set_auth_cookies
from core.models import ActiveSlot, Announcement, AuditLog, CustomUser, ManagerProfile, Player, Team


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AdminAuditTransactionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username="atomic-admin", email="atomic-admin@example.com",
            role=CustomUser.Role.ADMIN, is_staff=True,
        )
        cls.supporter = CustomUser.objects.create_user(
            username="atomic-fan", email="atomic-fan@example.com",
        )
        cls.team = Team.objects.create(local_name="Atomic", team_name="Club", slug="atomic-club")
        cls.open_team = Team.objects.create(local_name="Open", team_name="Club", slug="atomic-open")
        cls.managers = []
        for number in (1, 2):
            user = CustomUser.objects.create_user(
                username=f"atomic-manager-{number}", email=f"atomic-manager-{number}@example.com",
                role=CustomUser.Role.MANAGER,
            )
            cls.managers.append(ManagerProfile.objects.create(
                user=user, legacy_manager_id=98100 + number,
                team=cls.team if number == 1 else None,
            ))
        cls.player = Player.objects.create(
            first_name="Starting", last_name="Player", position_id=2, team=cls.team,
        )
        ActiveSlot.objects.create(team=cls.team, player=cls.player, slot_number=1)
        cls.announcement = Announcement.objects.create(title="Original", body="Original body", author=cls.admin)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def snapshot(self):
        return {
            model.__name__: list(model.objects.order_by("pk").values())
            for model in (CustomUser, ManagerProfile, Team, Player, ActiveSlot, Announcement,
                          AuditLog, OutstandingToken, BlacklistedToken)
        }

    def fail_audit(self, module, method, url, body=None):
        before = self.snapshot()
        # Insert the audit row first, then fail. Both that row and any earlier
        # business/lifecycle writes must disappear when the request rolls back.
        from core.audit import audit as real_audit

        def broken_audit(*args, **kwargs):
            real_audit(*args, **kwargs)
            raise RuntimeError("Audit persistence failed")

        with patch(f"administration_panel.views.{module}.audit", side_effect=broken_audit):
            with self.assertRaisesMessage(RuntimeError, "Audit persistence failed"):
                getattr(self.client, method)(url, body, format="json")
        self.assertEqual(self.snapshot(), before)

    def test_player_create_update_and_delete_roll_back_with_audit(self):
        cases = [
            ("post", "/api/admin/players/", {"first_name": "New", "last_name": "Player", "position": "Wing", "team": self.team.pk}),
            ("patch", f"/api/admin/players/{self.player.pk}/", {"team": self.open_team.pk, "status": "INJURED"}),
            ("delete", f"/api/admin/players/{self.player.pk}/", None),
        ]
        for method, url, body in cases:
            with self.subTest(method=method):
                self.fail_audit("players", method, url, body)

    def test_announcement_create_publish_and_delete_roll_back_with_audit(self):
        cases = [
            ("post", "/api/admin/announcements/", {"title": "New", "body": "New body", "status": "PUBLISHED"}),
            ("patch", f"/api/admin/announcements/{self.announcement.pk}/", {"title": "Changed", "status": "PUBLISHED"}),
            ("delete", f"/api/admin/announcements/{self.announcement.pk}/", None),
        ]
        for method, url, body in cases:
            with self.subTest(method=method):
                self.fail_audit("announcements", method, url, body)

    def test_account_creation_does_not_leave_users_or_manager_profiles(self):
        for role in ("USER", "MANAGER"):
            with self.subTest(role=role):
                body = {
                    "username": "created-account", "email": "created-account@example.com",
                    "password": "S7!qVm93-sturdy", "password_confirm": "S7!qVm93-sturdy", "role": role,
                }
                if role == "MANAGER":
                    body["legacy_manager_id"] = 98200
                self.fail_audit("users", "post", "/api/admin/users/", body)

    def test_account_deactivation_rolls_back_session_revocation(self):
        cookies = Response()
        set_auth_cookies(cookies, self.supporter)
        self.fail_audit("users", "patch", f"/api/admin/users/{self.supporter.pk}/", {"is_active": False})
        member = APIClient()
        member.credentials(HTTP_AUTHORIZATION=f'Bearer {cookies.cookies["access_token"].value}')
        self.assertEqual(member.get("/api/auth/me/").status_code, 200)

    def test_team_creation_status_cleanup_and_delete_roll_back_with_audit(self):
        cases = [
            ("post", "/api/admin/teams/", {"local_name": "Created", "team_name": "Club", "status": "ACTIVE", "accent_color": "#123abc"}),
            ("patch", f"/api/admin/teams/{self.team.pk}/", {"status": "ARCHIVED"}),
            ("delete", f"/api/admin/teams/{self.team.pk}/", None),
        ]
        for method, url, body in cases:
            with self.subTest(method=method):
                self.fail_audit("teams", method, url, body)

    def test_manager_assign_replace_and_withdraw_roll_back_with_audit(self):
        cases = [
            (self.managers[1], {"action": "assign", "team_id": self.open_team.pk}),
            (self.managers[1], {"action": "replace", "team_id": self.team.pk}),
            (self.managers[0], {"action": "withdraw"}),
        ]
        for manager, body in cases:
            with self.subTest(action=body["action"]):
                self.fail_audit("managers", "post", f"/api/admin/managers/{manager.pk}/assignment/", body)

    def test_caught_audit_integrity_error_also_rolls_back_appointment(self):
        before = self.snapshot()
        with patch("administration_panel.views.managers.audit", side_effect=IntegrityError("audit constraint failed")):
            response = self.client.post(
                f"/api/admin/managers/{self.managers[1].pk}/assignment/",
                {"action": "replace", "team_id": self.team.pk}, format="json",
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.snapshot(), before)

    def test_successful_mutation_retains_business_data_and_one_audit(self):
        before = AuditLog.objects.count()
        response = self.client.patch(
            f"/api/admin/players/{self.player.pk}/", {"status": "INJURED"}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.player.refresh_from_db()
        self.assertEqual(self.player.status_id, Player.Status.INJURED)
        self.assertFalse(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertEqual(AuditLog.objects.count(), before + 1)
        self.assertTrue(AuditLog.objects.filter(action="ADMIN_PLAYER_UPDATE", entity_id=str(self.player.pk)).exists())
