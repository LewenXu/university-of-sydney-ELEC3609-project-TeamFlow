import json

from django.test import TestCase
from rest_framework.response import Response
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from core.auth_utils import set_auth_cookies
from core.models import (
    ActiveSlot,
    AuditLog,
    CustomUser,
    ManagerProfile,
    Player,
    Team,
)
from core.serializers import validate_object_payload


class RequestBodyValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.supporter = CustomUser.objects.create_user(
            username="body-supporter",
            email="body-supporter@example.com",
        )

        cls.manager_user = CustomUser.objects.create_user(
            username="body-manager",
            email="body-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )

        cls.free_manager_user = CustomUser.objects.create_user(
            username="body-free-manager",
            email="body-free-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )

        cls.admin = CustomUser.objects.create_user(
            username="body-admin",
            email="body-admin@example.com",
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )

        cls.team = Team.objects.create(
            local_name="Body",
            team_name="Owls",
            slug="body-owls",
        )

        cls.manager = ManagerProfile.objects.create(
            user=cls.manager_user,
            legacy_manager_id=88001,
            team=cls.team,
        )

        cls.free_manager = ManagerProfile.objects.create(
            user=cls.free_manager_user,
            legacy_manager_id=88002,
        )

        cls.player = Player.objects.create(
            first_name="Body",
            last_name="Player",
            position=Player.Position.FULLBACK,
            team=cls.team,
        )

    def setUp(self):
        self.client = APIClient()

    def state(self):
        models = (
            ManagerProfile,
            Team,
            Player,
            ActiveSlot,
            OutstandingToken,
            BlacklistedToken,
            AuditLog,
        )

        return {
            model.__name__: list(
                model.objects.order_by("pk").values(),
            )
            for model in models
        }

    def post_json(self, path, value, user=None):
        client = APIClient()

        if user is not None:
            client.force_authenticate(user=user)
        else:
            client.cookies.update(self.client.cookies)

        return client.generic(
            "POST",
            path,
            json.dumps(value),
            content_type="application/json",
        )

    def assert_bad_shapes(self, path, user=None):
        before = self.state()

        for value in (
            [],
            [{}],
            "invalid",
            "",
            123,
            1.5,
            True,
            False,
            None,
        ):
            with self.subTest(path=path, value=value):
                response = self.post_json(path, value, user)

                self.assertEqual(response.status_code, 400)
                self.assertNotIn("access_token", response.cookies)
                self.assertNotIn("refresh_token", response.cookies)
                self.assertEqual(self.state(), before)

    def attach_session(self):
        response = Response()
        set_auth_cookies(response, self.supporter)
        self.client.cookies.update(response.cookies)

    def test_logout_rejects_non_object_json(self):
        self.assert_bad_shapes("/api/auth/logout/")

    def test_refresh_rejects_non_object_json(self):
        self.assert_bad_shapes("/api/auth/token/refresh/")

    def test_manager_assignment_rejects_non_object_json(self):
        self.assert_bad_shapes(
            "/api/manager/team/",
            self.manager_user,
        )

    def test_manager_lineup_rejects_non_object_json(self):
        self.assert_bad_shapes(
            "/api/manager/lineup/",
            self.manager_user,
        )

    def test_admin_assignment_rejects_non_object_json(self):
        self.assert_bad_shapes(
            f"/api/admin/managers/{self.manager.pk}/assignment/",
            self.admin,
        )

    def test_malformed_logout_does_not_revoke_existing_session(self):
        self.attach_session()

        self.assert_bad_shapes("/api/auth/logout/")

        current = self.client.get("/api/auth/me/")
        self.assertEqual(current.status_code, 200)

        logout = self.client.post(
            "/api/auth/logout/",
            {},
            format="json",
        )
        self.assertEqual(logout.status_code, 205)
        self.assertEqual(
            self.client.get("/api/auth/me/").status_code,
            401,
        )

    def test_malformed_refresh_does_not_rotate_existing_session(self):
        self.attach_session()
        original_refresh = self.client.cookies["refresh_token"].value

        self.assert_bad_shapes("/api/auth/token/refresh/")

        self.assertEqual(
            self.client.cookies["refresh_token"].value,
            original_refresh,
        )

        refreshed = self.client.post(
            "/api/auth/token/refresh/",
            {},
            format="json",
        )

        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(
            self.client.cookies["refresh_token"].value,
            original_refresh,
        )

    def test_empty_logout_and_missing_refresh_keep_existing_contract(self):
        self.assertEqual(
            self.client.post(
                "/api/auth/logout/",
                {},
                format="json",
            ).status_code,
            205,
        )

        self.assertEqual(
            self.client.post("/api/auth/logout/").status_code,
            205,
        )

        self.assertEqual(
            self.client.post(
                "/api/auth/token/refresh/",
                {},
                format="json",
            ).status_code,
            401,
        )

    def test_valid_manager_assignment_and_lineup_still_work(self):
        response = self.post_json(
            "/api/manager/team/",
            {"action": "withdraw"},
            self.manager_user,
        )
        self.assertEqual(response.status_code, 200)

        assigned = self.post_json(
            "/api/manager/team/",
            {
                "action": "assign",
                "team_id": self.team.pk,
            },
            self.free_manager_user,
        )
        self.assertEqual(assigned.status_code, 200)

        selected = self.post_json(
            "/api/manager/lineup/",
            {
                "player_id": self.player.pk,
                "slot_number": 1,
            },
            self.free_manager_user,
        )
        self.assertEqual(selected.status_code, 200)

        self.assertTrue(
            ActiveSlot.objects.filter(
                team=self.team,
                player=self.player,
                slot_number=1,
            ).exists(),
        )

    def test_valid_admin_assignment_still_works(self):
        path = f"/api/admin/managers/{self.manager.pk}/assignment/"

        response = self.post_json(
            path,
            {"action": "withdraw"},
            self.admin,
        )
        self.assertEqual(response.status_code, 200)

        self.manager.refresh_from_db()
        self.assertIsNone(self.manager.team_id)

        response = self.post_json(
            path,
            {
                "action": "assign",
                "team_id": self.team.pk,
            },
            self.admin,
        )
        self.assertEqual(response.status_code, 200)

        self.manager.refresh_from_db()
        self.assertEqual(self.manager.team_id, self.team.pk)

    def test_authentication_and_roles_remain_enforced(self):
        before = self.state()

        for path in (
            "/api/manager/team/",
            "/api/manager/lineup/",
            f"/api/admin/managers/{self.manager.pk}/assignment/",
        ):
            with self.subTest(path=path):
                anonymous = self.post_json(path, [], None)

                self.assertIn(
                    anonymous.status_code,
                    (401, 403),
                )

                wrong_role = self.post_json(
                    path,
                    [],
                    self.supporter,
                )

                self.assertEqual(wrong_role.status_code, 403)
                self.assertEqual(self.state(), before)

    def test_cookie_logout_and_refresh_still_require_csrf(self):
        self.attach_session()

        client = APIClient(enforce_csrf_checks=True)
        client.cookies.update(self.client.cookies)

        before = self.state()

        for path in (
            "/api/auth/logout/",
            "/api/auth/token/refresh/",
        ):
            with self.subTest(path=path):
                response = client.post(
                    path,
                    {},
                    format="json",
                )

                self.assertEqual(response.status_code, 403)
                self.assertEqual(self.state(), before)

    def test_object_validation_preserves_fields(self):
        payload = {
            "action": "assign",
            "team_id": self.team.pk,
        }

        self.assertEqual(
            validate_object_payload(payload),
            payload,
        )

    def test_invalid_json_is_rejected_without_side_effects(self):
        before = self.state()

        response = self.client.generic(
            "POST",
            "/api/auth/logout/",
            '{"refresh":',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.state(), before)