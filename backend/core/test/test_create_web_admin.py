from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from core.models import CustomUser


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CreateWebAdminTests(TestCase):
    def provision(self, password, confirmation=None):
        with (
            patch("builtins.input", side_effect=["operator@example.com", "league-operator"]),
            patch(
                "core.management.commands.create_web_admin.getpass.getpass",
                side_effect=[password, confirmation if confirmation is not None else password],
            ),
        ):
            output = StringIO()
            call_command("create_web_admin", stdout=output)
            return output.getvalue()

    def test_creates_hashed_website_admin_without_superuser_access_or_password_output(self):
        password = "rV8!tN6#zQ4@xL2$pJ9"
        output = self.provision(password)
        user = CustomUser.objects.get(email="operator@example.com")
        self.assertEqual(user.role, CustomUser.Role.ADMIN)
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(password))
        self.assertNotIn(password, output)

    def test_weak_or_mismatched_password_does_not_create_an_account(self):
        for password, confirmation in [("password", "password"), ("a-long-password", "different")]:
            with self.subTest(password=password):
                with self.assertRaises(CommandError):
                    self.provision(password, confirmation)
                self.assertFalse(CustomUser.objects.exists())

    def test_existing_account_is_not_overwritten_or_promoted(self):
        existing = CustomUser.objects.create_user(
            username="league-operator", email="operator@example.com", password="Original-password-742!"
        )
        with self.assertRaises(CommandError):
            self.provision("rV8!tN6#zQ4@xL2$pJ9")
        existing.refresh_from_db()
        self.assertEqual(existing.role, CustomUser.Role.USER)
        self.assertFalse(existing.is_staff)
        self.assertTrue(existing.check_password("Original-password-742!"))
