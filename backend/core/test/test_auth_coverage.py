"""Authentication boundary tests using persisted sessions and signed tokens."""

from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.utils import datetime_from_epoch

from core import auth_utils
from core.authentication import SessionJWTAuthentication
from core.models import CustomUser


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SessionBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = CustomUser.objects.create_user(
            username="session-boundaries", email="session-boundaries@example.com",
            password="Unrelated-secret-2026!", first_name="Session", last_name="Boundary",
        )

    def setUp(self):
        cache.clear()

    def issue(self):
        return auth_utils.set_auth_cookies(Response(), self.user)

    def test_deactivation_between_password_verification_and_cookie_issuance_creates_no_session(self):
        stale_user = CustomUser.objects.get(pk=self.user.pk)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        response = Response()

        with self.assertRaisesMessage(TokenError, "inactive"):
            auth_utils.set_auth_cookies(response, stale_user)

        self.assertFalse(response.cookies)
        self.assertFalse(OutstandingToken.objects.filter(user=self.user).exists())

    def test_signed_refresh_with_malformed_user_identity_is_rejected_without_revoking_valid_session(self):
        original = self.issue()
        count = OutstandingToken.objects.count()
        for malformed_identity in ("not-an-integer", {"id": self.user.pk}):
            with self.subTest(identity=malformed_identity):
                malformed = RefreshToken(str(original))
                malformed["user_id"] = malformed_identity

                with self.assertRaisesMessage(TokenError, "account is invalid"):
                    auth_utils.rotate_session_tokens(str(malformed))

                self.assertEqual(OutstandingToken.objects.count(), count)
                self.assertFalse(BlacklistedToken.objects.exists())
                self.assertEqual(SessionJWTAuthentication().get_user(original.access_token), self.user)

    def test_signed_logout_with_malformed_user_identity_cannot_revoke_another_session(self):
        original = self.issue()
        for malformed_identity in ("not-an-integer", [self.user.pk]):
            with self.subTest(identity=malformed_identity):
                malformed = AccessToken(str(original.access_token))
                malformed["user_id"] = malformed_identity
                # Parse the signed form as the logout endpoint does.
                validated = AccessToken(str(malformed))

                with self.assertRaisesMessage(TokenError, "account is invalid"):
                    auth_utils.revoke_token_session(validated)

                self.assertFalse(BlacklistedToken.objects.exists())
                self.assertEqual(SessionJWTAuthentication().get_user(original.access_token), self.user)

    def test_rotation_disabled_preserves_refresh_and_session_without_creating_successors(self):
        original = self.issue()
        raw_refresh = str(original)
        session = OutstandingToken.objects.get(jti=original["sid"])
        count = OutstandingToken.objects.count()
        # SimpleJWT caches these deployment settings on import. Patch only its
        # configuration values to exercise a valid non-rotating deployment.
        with patch.object(auth_utils.api_settings, "ROTATE_REFRESH_TOKENS", False):
            for _ in range(2):
                access, refresh = auth_utils.rotate_session_tokens(raw_refresh)
                self.assertEqual(refresh, raw_refresh)
                self.assertEqual(AccessToken(access)["sid"], original["sid"])
                self.assertEqual(SessionJWTAuthentication().get_user(AccessToken(access)), self.user)

        self.assertEqual(OutstandingToken.objects.count(), count)
        self.assertFalse(BlacklistedToken.objects.exists())
        session.refresh_from_db()
        self.assertEqual(session.expires_at, datetime_from_epoch(original["exp"]))

    def test_rotation_without_blacklisting_keeps_old_refresh_usable_as_configured(self):
        original = self.issue()
        raw_refresh = str(original)
        with patch.object(auth_utils.api_settings, "ROTATE_REFRESH_TOKENS", True), patch.object(
            auth_utils.api_settings, "BLACKLIST_AFTER_ROTATION", False
        ):
            access, refresh = auth_utils.rotate_session_tokens(raw_refresh)
            successor = RefreshToken(refresh)
            self.assertNotEqual(successor["jti"], original["jti"])
            self.assertEqual(successor["sid"], original["sid"])
            self.assertEqual(str(RefreshToken(raw_refresh)), raw_refresh)
            self.assertEqual(SessionJWTAuthentication().get_user(AccessToken(access)), self.user)

        self.assertFalse(BlacklistedToken.objects.exists())
        self.assertTrue(OutstandingToken.objects.filter(jti=successor["jti"]).exists())
        session = OutstandingToken.objects.get(jti=successor["sid"])
        self.assertEqual(session.expires_at, datetime_from_epoch(successor["exp"]))

    def test_access_only_cookie_update_does_not_replace_existing_refresh_cookie(self):
        original = self.issue()
        response = Response()
        response.set_cookie(auth_utils.REFRESH_COOKIE, str(original), httponly=True)
        access = str(original.access_token)

        auth_utils.set_token_cookies(response, access)

        self.assertEqual(response.cookies[auth_utils.ACCESS_COOKIE].value, access)
        self.assertEqual(response.cookies[auth_utils.REFRESH_COOKIE].value, str(original))
        self.assertTrue(response.cookies[auth_utils.ACCESS_COOKIE]["httponly"])
        self.assertEqual(response.cookies[auth_utils.ACCESS_COOKIE]["samesite"], "Lax")
