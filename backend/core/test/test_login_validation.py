import json
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from core.auth_utils import authenticate_identifier, resolve_login_user
from core.models import AuditLog, CustomUser, ManagerProfile
from core.serializers import LoginSerializer


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class LoginBoundaryTests(TestCase):
    endpoints = (
        "/api/auth/login/",
        "/api/admin/auth/login/",
    )

    @classmethod
    def setUpTestData(cls):
        cls.password = "  Boundary-passphrase-2026!  "
        cls.supporter = CustomUser.objects.create_user(
            username="boundaryfan",
            email="boundaryfan@example.com",
            password=cls.password,
        )
        cls.manager = CustomUser.objects.create_user(
            username="boundarymanager",
            email="boundarymanager@example.com",
            password=cls.password,
            role=CustomUser.Role.MANAGER,
        )
        ManagerProfile.objects.create(
            user=cls.manager,
            legacy_manager_id=765432,
        )
        cls.admin = CustomUser.objects.create_user(
            username="boundaryadmin",
            email="boundaryadmin@example.com",
            password=cls.password,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )

    def post(self, endpoint, payload):
        # These requests test input handling, not cumulative IP throttling.
        # Production throttles remain enabled and have separate existing tests.
        cache.clear()
        return APIClient().generic(
            "POST",
            endpoint,
            json.dumps(payload),
            content_type="application/json",
        )

    def assert_invalid(self, payload):
        before_users = list(
            CustomUser.objects.order_by("pk").values_list(
                "pk",
                "failed_login_attempts",
                "locked_until",
                "last_login",
            )
        )
        before_tokens = OutstandingToken.objects.count()
        before_audit = AuditLog.objects.count()

        for endpoint in self.endpoints:
            with self.subTest(endpoint=endpoint, payload=payload):
                response = self.post(endpoint, payload)
                self.assertEqual(
                    response.status_code,
                    400,
                    response.data,
                )
                self.assertNotIn("access_token", response.cookies)
                self.assertNotIn("refresh_token", response.cookies)

        self.assertEqual(
            list(
                CustomUser.objects.order_by("pk").values_list(
                    "pk",
                    "failed_login_attempts",
                    "locked_until",
                    "last_login",
                )
            ),
            before_users,
        )
        self.assertEqual(
            OutstandingToken.objects.count(),
            before_tokens,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_identifier_types_are_rejected_without_state_changes(self):
        for value in (
            123,
            1.5,
            True,
            False,
            None,
            [],
            ["name"],
            {},
            {"name": "x"},
        ):
            self.assert_invalid({
                "identifier": value,
                "password": self.password,
            })

    def test_password_types_are_rejected_without_state_changes(self):
        for value in (
            123,
            1.5,
            True,
            False,
            None,
            [],
            ["secret"],
            {},
            {"secret": "x"},
        ):
            self.assert_invalid({
                "identifier": self.supporter.email,
                "password": value,
            })

    def test_missing_blank_and_oversized_credentials_are_rejected(self):
        for payload in (
            {},
            {"identifier": self.supporter.email},
            {"password": self.password},
            {"identifier": "", "password": self.password},
            {"identifier": "   ", "password": self.password},
            {
                "identifier": self.supporter.email,
                "password": "",
            },
            {
                "identifier": "x" * 257,
                "password": self.password,
            },
            {
                "identifier": self.supporter.email,
                "password": "x" * 4097,
            },
        ):
            self.assert_invalid(payload)

    def test_non_object_json_is_rejected(self):
        for payload in (
            [],
            ["name", "secret"],
            123,
            True,
            None,
            "text",
        ):
            self.assert_invalid(payload)

    def test_identifier_is_trimmed_but_password_is_not(self):
        serializer = LoginSerializer(data={
            "identifier": "  boundaryfan@example.com  ",
            "password": self.password,
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data["identifier"],
            self.supporter.email,
        )
        self.assertEqual(
            serializer.validated_data["password"],
            self.password,
        )

        response = self.post(self.endpoints[0], {
            "identifier": "  boundaryfan@example.com  ",
            "password": self.password,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.supporter.pk)

        response = self.post(self.endpoints[0], {
            "identifier": self.supporter.email,
            "password": self.password.strip(),
        })
        self.assertEqual(response.status_code, 401)

    def test_supporter_and_manager_identifiers_still_work(self):
        cases = (
            (self.supporter, self.supporter.username),
            (self.supporter, self.supporter.email.upper()),
            (self.manager, self.manager.username),
            (self.manager, self.manager.email),
            (self.manager, "765432"),
            (self.manager, "000765432"),
        )
        for user, identifier in cases:
            response = self.post(self.endpoints[0], {
                "identifier": identifier,
                "password": self.password,
            })
            self.assertEqual(
                response.status_code,
                200,
                response.data,
            )
            self.assertEqual(response.data["id"], user.pk)
            self.assertTrue(
                response.cookies["access_token"]["httponly"],
            )

    def test_unusual_numeric_identifiers_do_not_crash(self):
        for identifier in (
            "9" * 256,
            "9223372036854775808",
            "²",
            "١٢٣",
            "１２３",
        ):
            for endpoint in self.endpoints:
                response = self.post(endpoint, {
                    "identifier": identifier,
                    "password": self.password,
                })
                self.assertEqual(
                    response.status_code,
                    401,
                    response.data,
                )

    def test_numeric_looking_usernames_still_resolve(self):
        for username in (
            "²",
            "١٢٣",
            "9223372036854775808",
        ):
            user = CustomUser.objects.create_user(
                username=username,
                email=(
                    f"numeric-{CustomUser.objects.count()}@example.com"
                ),
                password=self.password,
            )
            self.assertEqual(
                resolve_login_user(username).pk,
                user.pk,
            )

    def test_admin_entry_and_role_boundaries_are_preserved(self):
        for identifier in (
            self.admin.email,
            self.admin.username,
        ):
            response = self.post(self.endpoints[1], {
                "identifier": identifier,
                "password": self.password,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["id"], self.admin.pk)

        response = self.post(self.endpoints[0], {
            "identifier": self.admin.email,
            "password": self.password,
        })
        self.assertEqual(response.status_code, 403)

        response = self.post(self.endpoints[1], {
            "identifier": self.supporter.email,
            "password": self.password,
        })
        self.assertEqual(response.status_code, 403)

    def test_wrong_password_and_lockout_are_preserved(self):
        for endpoint, user in (
            (self.endpoints[0], self.supporter),
            (self.endpoints[1], self.admin),
        ):
            for _ in range(5):
                response = self.post(endpoint, {
                    "identifier": user.email,
                    "password": "wrong",
                })
                self.assertEqual(response.status_code, 401)

            user.refresh_from_db()
            self.assertIsNotNone(user.locked_until)

            response = self.post(endpoint, {
                "identifier": user.email,
                "password": self.password,
            })
            self.assertEqual(response.status_code, 423)

    def test_inactive_accounts_are_rejected(self):
        for endpoint, user in (
            (self.endpoints[0], self.supporter),
            (self.endpoints[1], self.admin),
        ):
            user.is_active = False
            user.save(update_fields=["is_active"])
            response = self.post(endpoint, {
                "identifier": user.email,
                "password": self.password,
            })
            self.assertEqual(response.status_code, 403)

    def test_helper_guards_and_lock_expiry(self):
        for identifier in (
            None,
            123,
            True,
            [],
            {},
            "",
            " ",
            "x" * 257,
        ):
            with self.assertNumQueries(0):
                self.assertIsNone(resolve_login_user(identifier))

        for password in (
            None,
            123,
            True,
            [],
            {},
            "",
            "x" * 4097,
        ):
            self.assertEqual(
                authenticate_identifier(
                    self.supporter.email,
                    password,
                ),
                (None, "invalid"),
            )

        self.assertEqual(
            authenticate_identifier(
                "missing-user",
                self.password,
            ),
            (None, "invalid"),
        )

        self.supporter.failed_login_attempts = 2
        self.supporter.locked_until = (
            timezone.now() - timedelta(seconds=1)
        )
        self.supporter.save(update_fields=[
            "failed_login_attempts",
            "locked_until",
        ])

        user, error = authenticate_identifier(
            self.supporter.email,
            self.password,
        )
        self.assertEqual(user.pk, self.supporter.pk)
        self.assertIsNone(error)

        self.supporter.refresh_from_db()
        self.assertEqual(self.supporter.failed_login_attempts, 0)
        self.assertIsNone(self.supporter.locked_until)