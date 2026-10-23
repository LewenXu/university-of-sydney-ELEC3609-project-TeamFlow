from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from core.audit import audit, client_ip
from core.auth_utils import authenticate_identifier, resolve_login_user, rotate_session_tokens
from core.models import AuditLog, CustomUser, ManagerProfile


FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class AuthenticationSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Strong-passphrase-2026!"
        cls.supporter = CustomUser.objects.create_user(
            username="cookiefan",
            email="cookiefan@example.com",
            password=cls.password,
            first_name="Cookie",
            last_name="Fan",
        )
        cls.manager = CustomUser.objects.create_user(
            username="securemanager",
            email="securemanager@example.com",
            password=cls.password,
            role=CustomUser.Role.MANAGER,
        )
        ManagerProfile.objects.create(user=cls.manager, legacy_manager_id=765432)
        cls.admin = CustomUser.objects.create_user(
            username="limitedadmin",
            email="limitedadmin@example.com",
            password=cls.password,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        cls.inactive = CustomUser.objects.create_user(
            username="inactivefan",
            email="inactivefan@example.com",
            password=cls.password,
            is_active=False,
        )
        cls.staff_supporter = CustomUser.objects.create_user(
            username="wrongrole",
            email="wrongrole@example.com",
            password=cls.password,
            role=CustomUser.Role.USER,
            is_staff=True,
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def login(self, identifier="cookiefan@example.com", password=None):
        return self.client.post(
            "/api/auth/login/",
            {"identifier": identifier, "password": password or self.password},
            format="json",
        )

    def test_real_cookie_jwt_requires_csrf_only_for_unsafe_requests(self):
        csrf = self.client.get("/api/csrf/")
        self.assertEqual(csrf.status_code, 200)
        self.assertIn("csrftoken", self.client.cookies)

        login = self.login()
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.cookies["access_token"]["httponly"])
        self.assertTrue(login.cookies["refresh_token"]["httponly"])

        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        denied = self.client.patch("/api/auth/me/", {"first_name": "Blocked"}, format="json")
        self.assertEqual(denied.status_code, 403)

        updated = self.client.patch(
            "/api/auth/me/",
            {"first_name": "Allowed", "avatar_color": "#112233"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf.data["csrfToken"],
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["first_name"], "Allowed")
        self.assertTrue(AuditLog.objects.filter(action="UPDATE_PROFILE", actor=self.supporter).exists())

    def test_bearer_authentication_does_not_require_cookie_csrf(self):
        login = self.login()
        access = login.cookies["access_token"].value
        bearer_client = APIClient(enforce_csrf_checks=True)
        bearer_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        response = bearer_client.patch("/api/auth/me/", {"last_name": "Bearer"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["last_name"], "Bearer")

    def test_cookie_authentication_rejects_invalid_access_token(self):
        self.client.cookies["access_token"] = "not-a-jwt"
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 401)

    def test_five_failed_logins_lock_account_then_expired_lock_allows_login(self):
        for _ in range(5):
            response = self.login(password="incorrect-password")
            self.assertEqual(response.status_code, 401)

        self.supporter.refresh_from_db()
        self.assertEqual(self.supporter.failed_login_attempts, 0)
        self.assertGreater(self.supporter.locked_until, timezone.now())
        self.assertEqual(self.login().status_code, 423)

        self.supporter.locked_until = timezone.now() - timedelta(seconds=1)
        self.supporter.failed_login_attempts = 2
        self.supporter.save(update_fields=["locked_until", "failed_login_attempts"])
        unlocked = self.login()
        self.assertEqual(unlocked.status_code, 200)
        self.supporter.refresh_from_db()
        self.assertIsNone(self.supporter.locked_until)
        self.assertEqual(self.supporter.failed_login_attempts, 0)

    def test_valid_password_for_inactive_user_returns_explicit_forbidden(self):
        public = self.login("inactivefan@example.com")
        admin = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "inactivefan@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(public.status_code, 403)
        self.assertEqual(admin.status_code, 403)

    def test_login_surfaces_reject_wrong_account_roles(self):
        public_admin = self.login("limitedadmin@example.com")
        manager_at_admin = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "securemanager@example.com", "password": self.password},
            format="json",
        )
        staff_wrong_role = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "wrongrole@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(public_admin.status_code, 403)
        self.assertEqual(manager_at_admin.status_code, 403)
        self.assertEqual(staff_wrong_role.status_code, 403)

    def test_admin_login_lock_and_invalid_credentials_responses(self):
        missing = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "missing@example.com", "password": self.password},
            format="json",
        )
        self.admin.locked_until = timezone.now() + timedelta(minutes=5)
        self.admin.save(update_fields=["locked_until"])
        locked = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": self.admin.email, "password": self.password},
            format="json",
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(locked.status_code, 423)

    def test_refresh_rotation_blacklists_old_token_and_logout_blacklists_new_one(self):
        csrf = self.client.get("/api/csrf/").data["csrfToken"]
        login = self.login()
        old_refresh = login.cookies["refresh_token"].value

        refreshed = self.client.post("/api/auth/token/refresh/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(refreshed.status_code, 200)
        new_refresh = refreshed.cookies["refresh_token"].value
        self.assertNotEqual(old_refresh, new_refresh)

        rejected_old = APIClient().post(
            "/api/auth/token/refresh/", {"refresh": old_refresh}, format="json"
        )
        self.assertEqual(rejected_old.status_code, 401)
        self.assertEqual(rejected_old.cookies["access_token"]["max-age"], 0)

        logout = self.client.post("/api/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(logout.status_code, 205)
        self.assertEqual(logout.cookies["refresh_token"]["max-age"], 0)
        rejected_new = APIClient().post(
            "/api/auth/token/refresh/", {"refresh": new_refresh}, format="json"
        )
        self.assertEqual(rejected_new.status_code, 401)

    def test_missing_refresh_and_invalid_logout_token_are_handled(self):
        missing = self.client.post("/api/auth/token/refresh/", {}, format="json")
        invalid_logout = self.client.post(
            "/api/auth/logout/", {"refresh": "invalid"}, format="json"
        )
        anonymous_logout = self.client.post("/api/auth/logout/", {}, format="json")
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(invalid_logout.status_code, 205)
        self.assertEqual(anonymous_logout.status_code, 205)

    def test_logout_revokes_current_access_and_refresh_without_ending_other_login(self):
        csrf = self.client.get("/api/csrf/").data["csrfToken"]
        first = self.login()
        access = first.cookies["access_token"].value
        refresh = first.cookies["refresh_token"].value
        independent = APIClient()
        second = independent.post(
            "/api/auth/login/", {"identifier": self.supporter.email, "password": self.password}, format="json"
        )
        self.assertEqual(second.status_code, 200)
        self.assertNotEqual(AccessToken(access)["sid"], AccessToken(second.cookies["access_token"].value)["sid"])

        logout = self.client.post("/api/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(logout.status_code, 205)
        replay = APIClient()
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        replay.cookies["access_token"] = access
        replay.credentials()
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        self.assertEqual(independent.get("/api/auth/me/").status_code, 200)

    def test_bearer_logout_revokes_session_without_refresh_or_csrf(self):
        access = self.login().cookies["access_token"].value
        bearer = APIClient(enforce_csrf_checks=True)
        bearer.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(bearer.post("/api/auth/logout/", {}, format="json").status_code, 205)
        self.assertEqual(bearer.get("/api/auth/me/").status_code, 401)

    def test_rotated_tokens_share_session_and_logout_revokes_older_access_tokens(self):
        csrf = self.client.get("/api/csrf/").data["csrfToken"]
        first = self.login()
        old_access = first.cookies["access_token"].value
        rotated = self.client.post("/api/auth/token/refresh/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(rotated.status_code, 200)
        new_access = rotated.cookies["access_token"].value
        self.assertEqual(AccessToken(old_access)["sid"], AccessToken(new_access)["sid"])
        older = APIClient()
        older.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(older.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf).status_code, 205)
        self.assertEqual(older.get("/api/auth/me/").status_code, 401)

    def test_cookie_refresh_requires_csrf_but_explicit_refresh_body_does_not(self):
        first = self.login()
        refresh = first.cookies["refresh_token"].value
        self.assertEqual(self.client.post("/api/auth/token/refresh/", {}, format="json").status_code, 403)
        explicit = APIClient(enforce_csrf_checks=True).post(
            "/api/auth/token/refresh/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(explicit.status_code, 200)

    def test_deactivation_revokes_old_tokens_even_after_account_is_reactivated(self):
        first = self.login()
        access = first.cookies["access_token"].value
        refresh = first.cookies["refresh_token"].value
        self.supporter.is_active = False
        self.supporter.save(update_fields=["is_active"])
        replay = APIClient()
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        self.supporter.is_active = True
        self.supporter.save(update_fields=["is_active"])
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": refresh}, format="json").status_code, 401)
        self.assertEqual(self.login().status_code, 200)

    def test_password_change_invalidates_existing_access_and_refresh(self):
        first = self.login()
        access = first.cookies["access_token"].value
        refresh = first.cookies["refresh_token"].value
        self.supporter.set_password("Changed-secret-2026!")
        self.supporter.save(update_fields=["password"])
        replay = APIClient()
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_tokens_without_server_side_login_session_require_reauthentication(self):
        refresh = RefreshToken.for_user(self.supporter)
        replay = APIClient()
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
        self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": str(refresh)}, format="json").status_code, 401)

    def test_explicit_bearer_credentials_override_stale_ambient_cookie(self):
        access = self.login().cookies["access_token"].value
        bearer = APIClient(enforce_csrf_checks=True)
        bearer.cookies["access_token"] = "stale-or-corrupt-token"
        bearer.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = bearer.patch("/api/auth/me/", {"last_name": "Header"}, format="json")
        self.assertEqual(response.status_code, 200)

    def test_logout_with_expired_access_still_revokes_session_using_refresh_cookie(self):
        csrf = self.client.get("/api/csrf/").data["csrfToken"]
        login = self.login()
        valid_access = login.cookies["access_token"].value
        expired_access = AccessToken(valid_access)
        expired_access.set_exp(from_time=timezone.now() - timedelta(hours=1), lifetime=timedelta(seconds=1))
        self.client.cookies["access_token"] = str(expired_access)
        response = self.client.post("/api/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 205)
        replay = APIClient()
        replay.credentials(HTTP_AUTHORIZATION=f"Bearer {valid_access}")
        self.assertEqual(replay.get("/api/auth/me/").status_code, 401)

    def test_failed_cookie_logout_without_csrf_preserves_session(self):
        self.login()
        self.assertEqual(self.client.post("/api/auth/logout/", {}, format="json").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_expired_or_deleted_session_anchor_rejects_access_and_refresh(self):
        for delete_anchor in (False, True):
            with self.subTest(delete_anchor=delete_anchor):
                self.client.cookies.clear()
                login = self.login()
                access = login.cookies["access_token"].value
                refresh = login.cookies["refresh_token"].value
                anchor = OutstandingToken.objects.get(jti=AccessToken(access)["sid"])
                if delete_anchor:
                    anchor.delete()
                else:
                    anchor.expires_at = timezone.now() - timedelta(seconds=1)
                    anchor.save(update_fields=["expires_at"])
                replay = APIClient()
                replay.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
                self.assertEqual(replay.get("/api/auth/me/").status_code, 401)
                self.assertEqual(APIClient().post("/api/auth/token/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_refresh_rotation_failure_rolls_back_blacklisting_and_keeps_old_session(self):
        login = self.login()
        old_refresh = login.cookies["refresh_token"].value
        with patch.object(RefreshToken, "outstand", side_effect=RuntimeError("simulated persistence failure")):
            with self.assertRaises(RuntimeError):
                rotate_session_tokens(old_refresh)
        self.assertEqual(str(RefreshToken(old_refresh)), old_refresh)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        refreshed = APIClient().post("/api/auth/token/refresh/", {"refresh": old_refresh}, format="json")
        self.assertEqual(refreshed.status_code, 200)

    def test_logout_clears_invalid_access_cookie_when_csrf_is_valid(self):
        csrf = self.client.get("/api/csrf/").data["csrfToken"]
        self.client.cookies["access_token"] = "expired-or-corrupt-token"
        response = self.client.post(
            "/api/auth/logout/", {}, format="json", HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(response.status_code, 205)
        self.assertEqual(response.cookies["access_token"]["max-age"], 0)

    def test_shared_login_throttle_limits_repeated_unknown_credentials(self):
        for _ in range(10):
            response = self.login("does-not-exist@example.com", "wrong-password")
            self.assertEqual(response.status_code, 401)
        limited = self.login("does-not-exist@example.com", "wrong-password")
        self.assertEqual(limited.status_code, 429)

    @override_settings(COOKIE_SECURE=True)
    def test_auth_cookies_honor_secure_deployment_setting(self):
        response = self.login()
        self.assertTrue(response.cookies["access_token"]["secure"])
        self.assertEqual(response.cookies["access_token"]["samesite"], "Lax")

    def test_identifier_resolution_and_audit_ip_paths(self):
        self.assertIsNone(resolve_login_user(""))
        self.assertIsNone(resolve_login_user("999999999"))
        self.assertEqual(resolve_login_user("  COOKIEFAN@EXAMPLE.COM  "), self.supporter)
        self.assertEqual(resolve_login_user("765432"), self.manager)

        factory = APIRequestFactory()
        forwarded = factory.get("/", HTTP_X_FORWARDED_FOR="203.0.113.9, 10.0.0.2")
        forwarded.user = AnonymousUser()
        event = audit(forwarded, "SYSTEM_TEST", "SYSTEM", detail="ok")
        self.assertEqual(event.ip_address, "203.0.113.9")

        direct = factory.get("/", REMOTE_ADDR="198.51.100.7")
        self.assertEqual(client_ip(direct), "198.51.100.7")

    def test_success_after_failed_attempt_resets_counter(self):
        user, error = authenticate_identifier(self.supporter.email, "wrong")
        self.assertIsNone(user)
        self.assertEqual(error, "invalid")
        user, error = authenticate_identifier(self.supporter.username.upper(), self.password)
        self.assertEqual(user.pk, self.supporter.pk)
        self.assertIsNone(error)
        self.supporter.refresh_from_db()
        self.assertEqual(self.supporter.failed_login_attempts, 0)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class RegistrationValidationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def payload(self, **changes):
        payload = {
            "username": "new-supporter",
            "email": "  NEW@EXAMPLE.COM ",
            "first_name": "New",
            "last_name": "Supporter",
            "password": "Strong-registration-2026!",
            "password_confirm": "Strong-registration-2026!",
        }
        payload.update(changes)
        return payload

    def test_registration_normalizes_email_and_records_actor_audit(self):
        response = self.client.post("/api/auth/register/", self.payload(), format="json")
        self.assertEqual(response.status_code, 201)
        user = CustomUser.objects.get(email="new@example.com")
        self.assertEqual(user.role, CustomUser.Role.USER)
        self.assertTrue(AuditLog.objects.filter(action="REGISTER", actor=user).exists())

    def test_registration_rejects_mismatch_and_weak_passwords(self):
        mismatch = self.client.post(
            "/api/auth/register/",
            self.payload(password_confirm="Different-registration-2026!"),
            format="json",
        )
        numeric = self.client.post(
            "/api/auth/register/",
            self.payload(username="numeric", email="numeric@example.com", password="123456789012", password_confirm="123456789012"),
            format="json",
        )
        short = self.client.post(
            "/api/auth/register/",
            self.payload(username="short", email="short@example.com", password="A1!short", password_confirm="A1!short"),
            format="json",
        )
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(numeric.status_code, 400)
        self.assertEqual(short.status_code, 400)

    def test_registration_requires_nonblank_first_and_last_names_without_creating_accounts(self):
        for field in ("first_name", "last_name"):
            for value in (None, "", "   "):
                with self.subTest(field=field, value=value):
                    cache.clear()
                    payload = self.payload()
                    if value is None:
                        payload.pop(field)
                    else:
                        payload[field] = value
                    before = CustomUser.objects.count()
                    response = self.client.post("/api/auth/register/", payload, format="json")
                    self.assertEqual(response.status_code, 400)
                    self.assertIn(field, response.data)
                    self.assertEqual(CustomUser.objects.count(), before)

    def test_registration_rejects_password_similar_to_every_submitted_identity_field(self):
        for field, value in (
            ("username", "uniqueidentity2026"),
            ("first_name", "AlexandriaMontgomery"),
            ("last_name", "FitzgeraldMontgomery"),
            ("email", "uniquelyidentifiable@example.net"),
        ):
            with self.subTest(field=field):
                cache.clear()
                payload = self.payload(**{field: value, "password": value, "password_confirm": value})
                response = self.client.post("/api/auth/register/", payload, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(CustomUser.objects.count(), 0)

    def test_registration_accepts_valid_eight_character_password_per_srs(self):
        response = self.client.post(
            "/api/auth/register/", self.payload(password="Q7!z9@k2", password_confirm="Q7!z9@k2"), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(CustomUser.objects.get(username="new-supporter").check_password("Q7!z9@k2"))

    def test_invalid_identity_constraints_leave_no_partial_account(self):
        for changes in (
            {"username": "x" * 151}, {"first_name": "x" * 151},
            {"last_name": "x" * 151}, {"email": "invalid-email"},
        ):
            with self.subTest(changes=changes):
                response = self.client.post("/api/auth/register/", self.payload(**changes), format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(CustomUser.objects.count(), 0)
