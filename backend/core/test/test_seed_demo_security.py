from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from core.models import CustomUser, Team


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SeedDemoSecurityTests(TestCase):
    @override_settings(IS_PRODUCTION=True)
    def test_production_rejects_public_demo_accounts_without_creating_data(self):
        with self.assertRaisesMessage(CommandError, "disabled in production"):
            call_command("seed_demo", verbosity=0)
        self.assertFalse(CustomUser.objects.exists())
        self.assertFalse(Team.objects.exists())

    def test_seed_is_idempotent_and_platform_admin_is_not_superuser(self):
        call_command("seed_demo", reset_passwords=True, verbosity=0)
        admin = CustomUser.objects.get(email="admin@teamflow.demo")
        admin.is_superuser = True
        admin.save(update_fields=["is_superuser"])

        call_command("seed_demo", verbosity=0)

        admin.refresh_from_db()
        self.assertEqual(admin.role, CustomUser.Role.ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertFalse(admin.is_superuser)
        self.assertEqual(Team.objects.count(), 7)
