from unittest.mock import patch

from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from core.auth_utils import resolve_login_user
from core.models import AuditLog, CustomUser, ManagerProfile
from core.serializers import (
    AdminUserCreateSerializer,
    RegisterSerializer,
    UserSerializer,
)


WIDE_ALICE = "\uff41\uff4c\uff49\uff43\uff45"
PASSWORD = "R7!kL3#qW9@t"


@override_settings(CACHES={
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "username-normalization-tests",
    },
})
class UsernameNormalizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.existing = CustomUser.objects.create_user(
            username="2",
            email="existing@example.com",
        )

        cls.target = CustomUser.objects.create_user(
            username="target-user",
            email="target@example.com",
            password=PASSWORD,
        )

        cls.admin = CustomUser.objects.create_user(
            username="username-admin",
            email="username-admin@example.com",
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def payload(self, **changes):
        data = {
            "username": WIDE_ALICE,
            "email": "new-user@example.com",
            "first_name": "Test",
            "last_name": "Person",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }
        data.update(changes)
        return data

    def counts(self):
        return (
            CustomUser.objects.count(),
            ManagerProfile.objects.count(),
            OutstandingToken.objects.count(),
            AuditLog.objects.count(),
        )

    def register(self, data):
        cache.clear()
        self.client.force_authenticate(user=None)
        self.client.cookies.clear()

        return self.client.post(
            "/api/auth/register/",
            data,
            format="json",
        )

    def test_registration_rejects_normalized_collision_without_side_effects(self):
        before = self.counts()

        response = self.register(
            self.payload(username="\u00b2"),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)
        self.assertEqual(self.counts(), before)
        self.assertNotIn("access_token", response.cookies)
        self.assertNotIn("refresh_token", response.cookies)

    def test_admin_creation_rejects_normalized_collision(self):
        before = self.counts()
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/admin/users/",
            self.payload(
                username="\u00b2",
                role="MANAGER",
                legacy_manager_id=87321,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)
        self.assertEqual(self.counts(), before)

    def test_profile_collision_preserves_all_fields(self):
        before = CustomUser.objects.filter(
            pk=self.target.pk,
        ).values().get()

        before_counts = self.counts()
        self.client.force_authenticate(user=self.target)

        response = self.client.patch(
            "/api/auth/me/",
            {
                "username": "\u00b2",
                "first_name": "Must not be saved",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)

        self.assertEqual(
            CustomUser.objects.filter(
                pk=self.target.pk,
            ).values().get(),
            before,
        )
        self.assertEqual(self.counts(), before_counts)

    def test_registration_stores_canonical_username_and_login_works(self):
        response = self.register(self.payload())

        self.assertEqual(response.status_code, 201)

        user = CustomUser.objects.get(email="new-user@example.com")

        self.assertEqual(user.username, "alice")
        self.assertEqual(response.data["username"], "alice")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(resolve_login_user(WIDE_ALICE).pk, user.pk)

        for identifier in (WIDE_ALICE, "alice"):
            with self.subTest(identifier=identifier):
                self.client.cookies.clear()

                login = self.client.post(
                    "/api/auth/login/",
                    {
                        "identifier": identifier,
                        "password": PASSWORD,
                    },
                    format="json",
                )

                self.assertEqual(login.status_code, 200)
                self.assertEqual(login.data["id"], user.pk)

    def test_profile_update_stores_canonical_username_and_remains_loginable(self):
        self.client.force_authenticate(user=self.target)

        response = self.client.patch(
            "/api/auth/me/",
            {"username": WIDE_ALICE},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.target.refresh_from_db()

        self.assertEqual(self.target.username, "alice")
        self.assertEqual(
            resolve_login_user(WIDE_ALICE).pk,
            self.target.pk,
        )

        self.client.force_authenticate(user=None)
        self.client.cookies.clear()

        login = self.client.post(
            "/api/auth/login/",
            {
                "identifier": WIDE_ALICE,
                "password": PASSWORD,
            },
            format="json",
        )

        self.assertEqual(login.status_code, 200)

    def test_equivalent_own_username_is_allowed(self):
        wide = "".join(
            chr(ord(char) + 0xFEE0)
            for char in self.target.username
        )

        self.client.force_authenticate(user=self.target)

        response = self.client.patch(
            "/api/auth/me/",
            {"username": wide},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.target.refresh_from_db()

        self.assertEqual(self.target.username, "target-user")

    def test_profile_update_without_username_preserves_username(self):
        self.client.force_authenticate(user=self.target)

        response = self.client.patch(
            "/api/auth/me/",
            {"first_name": "Updated"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.target.refresh_from_db()

        self.assertEqual(self.target.username, "target-user")
        self.assertEqual(self.target.first_name, "Updated")

    def test_admin_manager_creation_normalizes_username(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/admin/users/",
            self.payload(
                role="MANAGER",
                legacy_manager_id=87321,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        user = CustomUser.objects.get(email="new-user@example.com")

        self.assertEqual(user.username, "alice")
        self.assertEqual(user.role, CustomUser.Role.MANAGER)
        self.assertEqual(
            user.manager_profile.legacy_manager_id,
            87321,
        )
        self.assertTrue(user.check_password(PASSWORD))

    def test_raw_and_normalized_length_limits_are_checked(self):
        before = self.counts()

        for username in ("x" * 151, "\ufb03" * 51):
            with self.subTest(username=username):
                response = self.register(
                    self.payload(username=username),
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn("username", response.data)

        self.assertEqual(self.counts(), before)

    def test_normalized_length_of_150_is_allowed(self):
        response = self.register(
            self.payload(username="\ufb03" * 50),
        )

        self.assertEqual(response.status_code, 201)

        user = CustomUser.objects.get(email="new-user@example.com")

        self.assertEqual(user.username, "ffi" * 50)
        self.assertEqual(len(user.username), 150)

    def test_invalid_types_blank_and_normalized_characters_are_rejected(self):
        before = self.counts()

        for username in (
            None,
            True,
            123,
            [],
            {},
            "",
            "   ",
            "\u00bd",
        ):
            with self.subTest(username=username):
                response = self.register(
                    self.payload(username=username),
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn("username", response.data)

        self.assertEqual(self.counts(), before)

    def test_case_insensitive_uniqueness_is_preserved(self):
        response = self.register(
            self.payload(username="TARGET-USER"),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)

    def test_password_similarity_uses_canonical_username(self):
        before = self.counts()

        response = self.register(
            self.payload(
                password="alice123!",
                password_confirm="alice123!",
            ),
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.data)
        self.assertIn("similar", str(response.data).lower())
        self.assertEqual(self.counts(), before)

    def test_registration_rechecks_uniqueness_after_validation(self):
        original = RegisterSerializer.create
        before = self.counts()

        def occupied_after_validation(serializer, data):
            CustomUser.objects.create_user(
                username=data["username"],
                email="race-winner@example.com",
            )
            return original(serializer, data)

        with patch.object(
            RegisterSerializer,
            "create",
            new=occupied_after_validation,
        ):
            response = self.register(self.payload())

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)
        self.assertFalse(
            CustomUser.objects.filter(
                email="new-user@example.com",
            ).exists(),
        )
        self.assertEqual(
            self.counts(),
            (before[0] + 1, *before[1:]),
        )

    def test_profile_rechecks_uniqueness_after_validation(self):
        original = UserSerializer.update

        before = CustomUser.objects.filter(
            pk=self.target.pk,
        ).values().get()

        self.client.force_authenticate(user=self.target)

        def occupied_after_validation(serializer, instance, data):
            CustomUser.objects.create_user(
                username=data["username"],
                email="race-winner@example.com",
            )
            return original(serializer, instance, data)

        with patch.object(
            UserSerializer,
            "update",
            new=occupied_after_validation,
        ):
            response = self.client.patch(
                "/api/auth/me/",
                {
                    "username": WIDE_ALICE,
                    "first_name": "Must not be saved",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("username", response.data)
        self.assertEqual(
            CustomUser.objects.filter(
                pk=self.target.pk,
            ).values().get(),
            before,
        )

    def test_manager_profile_failure_rolls_back_account_creation(self):
        serializer = AdminUserCreateSerializer(
            data=self.payload(
                role="MANAGER",
                legacy_manager_id=87321,
            ),
        )
        serializer.is_valid(raise_exception=True)

        before = self.counts()

        with patch(
            "core.serializers.users.ManagerProfile.objects.create",
            side_effect=IntegrityError("forced profile failure"),
        ):
            with self.assertRaises(IntegrityError):
                serializer.save()

        self.assertEqual(self.counts(), before)

    def test_unrelated_registration_integrity_error_is_not_mislabeled(self):
        serializer = RegisterSerializer(data=self.payload())
        serializer.is_valid(raise_exception=True)

        before = self.counts()

        with patch(
            "core.serializers.users.CustomUser.objects.create_user",
            side_effect=IntegrityError("unrelated write failure"),
        ):
            with self.assertRaises(IntegrityError):
                serializer.save()

        self.assertEqual(self.counts(), before)