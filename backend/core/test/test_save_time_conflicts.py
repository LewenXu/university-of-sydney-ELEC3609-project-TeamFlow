"""Unique values taken by a competing request between validation and save.

Field validators run before the write transaction opens, so another request
can occupy an email, manager ID or team identity in between. Each scenario is
exercised two ways:

* the rival value appears before the write starts, which the in-transaction
  recheck must report; and
* the in-transaction recheck is blinded for its first call, so the real SQL
  unique constraint fires and the post-rollback recheck must report it.

Either way the client must receive a controlled 400 rather than an unhandled
IntegrityError, and nothing from the failed request may be left behind.
"""

from contextlib import nullcontext
from unittest.mock import patch

from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from core.serializers import users as core_serializers
from core.auth_utils import MAX_LEGACY_MANAGER_ID, resolve_login_user
from core.models import AuditLog, CustomUser, ManagerProfile, Team
from core.serializers import (
    AdminUserCreateSerializer,
    RegisterSerializer,
    TeamWriteSerializer,
    UserSerializer,
)


PASSWORD = "R7!kL3#qW9@t"

TEST_SETTINGS = {
    "PASSWORD_HASHERS": [
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
    "CACHES": {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "save-time-conflict-tests",
        },
    },
}


def skip_first_call(real):
    """Make only the first (in-transaction) conflict check see nothing."""
    calls = []

    def wrapper(*args, **kwargs):
        calls.append(True)

        if len(calls) == 1:
            return None

        return real(*args, **kwargs)

    return wrapper


def blind_account_check(blind):
    if not blind:
        return nullcontext()

    return patch(
        "core.serializers.users._check_account_available",
        new=skip_first_call(core_serializers._check_account_available),
    )


def blind_team_check(blind):
    if not blind:
        return nullcontext()

    return patch.object(
        TeamWriteSerializer,
        "_raise_conflicts",
        new=staticmethod(
            skip_first_call(TeamWriteSerializer._raise_conflicts),
        ),
    )


@override_settings(**TEST_SETTINGS)
class SaveTimeConflictBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username="conflict-admin",
            email="conflict-admin@example.com",
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )
        cls.supporter = CustomUser.objects.create_user(
            username="conflict-supporter",
            email="conflict-supporter@example.com",
            password=PASSWORD,
            first_name="Casey",
            last_name="Supporter",
        )
        cls.team = Team.objects.create(
            local_name="Conflict",
            team_name="Owls",
            slug="conflict-owls",
        )
        manager_user = CustomUser.objects.create_user(
            username="conflict-manager",
            email="conflict-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )
        cls.manager = ManagerProfile.objects.create(
            user=manager_user,
            legacy_manager_id=66001,
            team=cls.team,
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def counts(self):
        return (
            CustomUser.objects.count(),
            ManagerProfile.objects.count(),
            Team.objects.count(),
            AuditLog.objects.count(),
            OutstandingToken.objects.count(),
        )


class LegacyManagerIdRangeTests(SaveTimeConflictBase):
    def payload(self, **changes):
        data = {
            "username": "range-manager",
            "email": "range-manager@example.com",
            "first_name": "Range",
            "last_name": "Manager",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "role": "MANAGER",
            "legacy_manager_id": 70001,
        }
        data.update(changes)
        return data

    def test_out_of_range_ids_return_a_field_error_without_side_effects(self):
        self.client.force_authenticate(user=self.admin)
        before = self.counts()

        for value in (
            MAX_LEGACY_MANAGER_ID + 1,
            str(MAX_LEGACY_MANAGER_ID + 1),
            2**64,
            "9" * 40,
        ):
            with self.subTest(value=value):
                response = self.client.post(
                    "/api/admin/users/",
                    self.payload(legacy_manager_id=value),
                    format="json",
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("legacy_manager_id", response.data)
                self.assertEqual(self.counts(), before)

    def test_invalid_ids_are_still_rejected(self):
        self.client.force_authenticate(user=self.admin)
        before = self.counts()

        for value in (0, -1, "abc", 1.5, None):
            with self.subTest(value=value):
                response = self.client.post(
                    "/api/admin/users/",
                    self.payload(legacy_manager_id=value),
                    format="json",
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("legacy_manager_id", response.data)
                self.assertEqual(self.counts(), before)

    def test_maximum_id_is_accepted_and_matches_the_login_lookup(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/admin/users/",
            self.payload(legacy_manager_id=MAX_LEGACY_MANAGER_ID),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)

        profile = ManagerProfile.objects.get(
            legacy_manager_id=MAX_LEGACY_MANAGER_ID,
        )

        self.assertEqual(profile.user.email, "range-manager@example.com")
        self.assertEqual(
            resolve_login_user(str(MAX_LEGACY_MANAGER_ID)).pk,
            profile.user_id,
        )


class EmailSaveConflictTests(SaveTimeConflictBase):
    def occupy_email(self, email):
        return CustomUser.objects.create_user(
            username="email-rival",
            email=email,
        )

    def register_payload(self):
        return {
            "username": "email-racer",
            "email": "email-racer@example.com",
            "first_name": "Eli",
            "last_name": "Racer",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }

    def admin_payload(self):
        return {
            "username": "email-admin-made",
            "email": "email-admin-made@example.com",
            "first_name": "Ada",
            "last_name": "Made",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "role": "USER",
        }

    def check_register(self, *, blind):
        original = RegisterSerializer.create
        before = self.counts()

        def occupied_after_validation(serializer, validated_data):
            self.occupy_email(validated_data["email"])
            return original(serializer, validated_data)

        with patch.object(
            RegisterSerializer,
            "create",
            new=occupied_after_validation,
        ), blind_account_check(blind):
            response = self.client.post(
                "/api/auth/register/",
                self.register_payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("email", response.data)
        self.assertFalse(
            CustomUser.objects.filter(username="email-racer").exists(),
        )
        # Only the rival account exists; no session or audit row was made.
        self.assertEqual(self.counts(), (before[0] + 1, *before[1:]))
        self.assertNotIn("access_token", response.cookies)
        self.assertNotIn("refresh_token", response.cookies)

    def check_admin_create(self, *, blind):
        original = AdminUserCreateSerializer.is_valid
        before = self.counts()
        self.client.force_authenticate(user=self.admin)

        def occupied_after_validation(serializer, *args, **kwargs):
            result = original(serializer, *args, **kwargs)
            validated_data = serializer.validated_data
            # This rival write precedes the resource transaction, so a failed
            # request cannot roll it back as if it were its own work.
            self.occupy_email(validated_data["email"])
            return result

        with patch.object(
            AdminUserCreateSerializer,
            "is_valid",
            new=occupied_after_validation,
        ), blind_account_check(blind):
            response = self.client.post(
                "/api/admin/users/",
                self.admin_payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("email", response.data)
        self.assertFalse(
            CustomUser.objects.filter(username="email-admin-made").exists(),
        )
        self.assertEqual(self.counts(), (before[0] + 1, *before[1:]))

    def check_profile_update(self, *, blind):
        original = UserSerializer.update
        before = CustomUser.objects.filter(
            pk=self.supporter.pk,
        ).values().get()
        before_audit = AuditLog.objects.count()
        self.client.force_authenticate(user=self.supporter)

        def occupied_after_validation(serializer, instance, validated_data):
            self.occupy_email(validated_data["email"])
            return original(serializer, instance, validated_data)

        with patch.object(
            UserSerializer,
            "update",
            new=occupied_after_validation,
        ), blind_account_check(blind):
            response = self.client.patch(
                "/api/auth/me/",
                {
                    "email": "taken-late@example.com",
                    "first_name": "Must not be saved",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("email", response.data)
        self.assertEqual(
            CustomUser.objects.filter(pk=self.supporter.pk).values().get(),
            before,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_registration_email_taken_before_save_returns_400(self):
        self.check_register(blind=False)

    def test_registration_email_constraint_violation_returns_400(self):
        self.check_register(blind=True)

    def test_admin_creation_email_taken_before_save_returns_400(self):
        self.check_admin_create(blind=False)

    def test_admin_creation_email_constraint_violation_returns_400(self):
        self.check_admin_create(blind=True)

    def test_profile_update_email_taken_before_save_returns_400(self):
        self.check_profile_update(blind=False)

    def test_profile_update_email_constraint_violation_returns_400(self):
        self.check_profile_update(blind=True)

    def test_own_email_in_any_case_is_not_a_conflict(self):
        self.client.force_authenticate(user=self.supporter)

        response = self.client.patch(
            "/api/auth/me/",
            {
                "email": self.supporter.email.upper(),
                "first_name": "Still fine",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)

        self.supporter.refresh_from_db()

        self.assertEqual(self.supporter.email, "conflict-supporter@example.com")
        self.assertEqual(self.supporter.first_name, "Still fine")

    def test_unrelated_integrity_error_on_profile_update_is_not_mislabeled(self):
        serializer = UserSerializer(
            self.supporter,
            data={"email": "unrelated@example.com"},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)

        with patch(
            "rest_framework.serializers.ModelSerializer.update",
            side_effect=IntegrityError("unrelated write failure"),
        ):
            with self.assertRaises(IntegrityError):
                serializer.save()

        self.supporter.refresh_from_db()

        self.assertEqual(self.supporter.email, "conflict-supporter@example.com")


class ManagerIdSaveConflictTests(SaveTimeConflictBase):
    def payload(self):
        return {
            "username": "id-racer",
            "email": "id-racer@example.com",
            "first_name": "Ida",
            "last_name": "Racer",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
            "role": "MANAGER",
            "legacy_manager_id": 71001,
        }

    def check_admin_create(self, *, blind):
        original = AdminUserCreateSerializer.is_valid
        before = self.counts()
        self.client.force_authenticate(user=self.admin)

        def occupied_after_validation(serializer, *args, **kwargs):
            result = original(serializer, *args, **kwargs)
            validated_data = serializer.validated_data
            # This rival write precedes the resource transaction, so a failed
            # request cannot roll it back as if it were its own work.
            rival = CustomUser.objects.create_user(
                username="id-rival",
                email="id-rival@example.com",
                role=CustomUser.Role.MANAGER,
            )
            ManagerProfile.objects.create(
                user=rival,
                legacy_manager_id=validated_data["legacy_manager_id"],
            )
            return result

        with patch.object(
            AdminUserCreateSerializer,
            "is_valid",
            new=occupied_after_validation,
        ), blind_account_check(blind):
            response = self.client.post(
                "/api/admin/users/",
                self.payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("legacy_manager_id", response.data)

        # The account and its manager profile commit or roll back together:
        # only the rival account and profile exist afterwards.
        self.assertFalse(
            CustomUser.objects.filter(username="id-racer").exists(),
        )
        self.assertEqual(
            ManagerProfile.objects.filter(legacy_manager_id=71001).count(),
            1,
        )
        self.assertEqual(
            self.counts(),
            (before[0] + 1, before[1] + 1, *before[2:]),
        )

    def test_manager_id_taken_before_save_returns_400(self):
        self.check_admin_create(blind=False)

    def test_manager_id_constraint_violation_returns_400_and_rolls_back(self):
        self.check_admin_create(blind=True)


class TeamIdentitySaveConflictTests(SaveTimeConflictBase):
    def payload(self, **changes):
        data = {
            "local_name": "Race",
            "team_name": "Identity",
            "slug": "race-identity-late",
            "accent_color": "#123456",
            "status": "ACTIVE",
        }
        data.update(changes)
        return data

    def check_create(self, *, blind):
        original = TeamWriteSerializer.is_valid
        before_audit = AuditLog.objects.count()
        self.client.force_authenticate(user=self.admin)

        def occupied_after_validation(serializer, *args, **kwargs):
            result = original(serializer, *args, **kwargs)
            validated_data = serializer.validated_data
            # This rival write precedes the resource transaction, so a failed
            # request cannot roll it back as if it were its own work.
            # Same names, different slug: only unique_team_identity applies.
            Team.objects.create(
                local_name=validated_data["local_name"],
                team_name=validated_data["team_name"],
                slug="race-identity-winner",
            )
            return result

        with patch.object(
            TeamWriteSerializer,
            "is_valid",
            new=occupied_after_validation,
        ), blind_team_check(blind):
            response = self.client.post(
                "/api/admin/teams/",
                self.payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("non_field_errors", response.data)
        self.assertFalse(
            Team.objects.filter(slug="race-identity-late").exists(),
        )
        self.assertEqual(
            Team.objects.filter(
                local_name="Race",
                team_name="Identity",
            ).count(),
            1,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def check_update(self, *, blind):
        original = TeamWriteSerializer.update
        before_team = Team.objects.filter(pk=self.team.pk).values().get()
        before_manager = ManagerProfile.objects.filter(
            pk=self.manager.pk,
        ).values().get()
        before_audit = AuditLog.objects.count()
        self.client.force_authenticate(user=self.admin)

        def occupied_after_validation(
            serializer,
            instance,
            validated_data,
        ):
            Team.objects.create(
                local_name=validated_data["local_name"],
                team_name=validated_data["team_name"],
                slug="race-update-winner",
            )
            return original(serializer, instance, validated_data)

        with patch.object(
            TeamWriteSerializer,
            "update",
            new=occupied_after_validation,
        ), blind_team_check(blind):
            response = self.client.patch(
                f"/api/admin/teams/{self.team.pk}/",
                {
                    "local_name": "Race",
                    "team_name": "Update",
                    "status": "ARCHIVED",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("non_field_errors", response.data)

        # The rolled-back edit must not archive the team or drop its manager.
        self.assertEqual(
            Team.objects.filter(pk=self.team.pk).values().get(),
            before_team,
        )
        self.assertEqual(
            ManagerProfile.objects.filter(
                pk=self.manager.pk,
            ).values().get(),
            before_manager,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_create_identity_taken_before_save_returns_400(self):
        self.check_create(blind=False)

    def test_create_identity_constraint_violation_returns_400(self):
        self.check_create(blind=True)

    def test_update_identity_taken_before_save_preserves_state(self):
        self.check_update(blind=False)

    def test_update_identity_constraint_violation_preserves_state(self):
        self.check_update(blind=True)

    def test_unchanged_identity_is_not_a_conflict(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.patch(
            f"/api/admin/teams/{self.team.pk}/",
            {
                "local_name": self.team.local_name,
                "team_name": self.team.team_name,
                "description": "Same identity",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)

        self.team.refresh_from_db()

        self.assertEqual(self.team.description, "Same identity")

    def test_duplicate_identity_with_different_slug_is_still_rejected(self):
        self.client.force_authenticate(user=self.admin)
        before = self.counts()

        response = self.client.post(
            "/api/admin/teams/",
            self.payload(
                local_name=self.team.local_name,
                team_name=self.team.team_name,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(self.counts(), before)

    def test_unrelated_integrity_error_on_update_is_not_mislabeled(self):
        serializer = TeamWriteSerializer(
            self.team,
            data={"description": "Unrelated"},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)

        with patch(
            "rest_framework.serializers.ModelSerializer.update",
            side_effect=IntegrityError("unrelated write failure"),
        ):
            with self.assertRaises(IntegrityError):
                serializer.save()

        self.team.refresh_from_db()

        self.assertEqual(self.team.description, "")