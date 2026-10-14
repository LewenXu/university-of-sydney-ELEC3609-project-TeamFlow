from django.core.management import call_command
from django.test import TestCase, override_settings

from core.models import CustomUser, Team


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SeedDemoSecurityTests(TestCase):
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
