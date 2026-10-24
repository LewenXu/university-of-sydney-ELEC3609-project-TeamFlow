"""Service results and atomic profile writes preserve user-visible behaviour."""

from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.account_services import AccountService
from core.models import ActiveSlot, AuditLog, CustomUser, ManagerProfile, Player, Team
from core.services import LeagueService


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ServiceBoundaryTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username='boundary-fan', email='boundary-fan@example.com', first_name='Before',
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_profile_audit_failure_rolls_back_every_changed_field(self):
        with patch('core.views.auth.audit', side_effect=RuntimeError('audit offline')):
            with self.assertRaises(RuntimeError):
                self.client.patch('/api/auth/me/', {
                    'first_name': 'After', 'phone_number': '0412345678',
                }, format='json')
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Before')
        self.assertEqual(self.user.phone_number, '')
        self.assertFalse(AuditLog.objects.filter(action='UPDATE_PROFILE').exists())

    def test_profile_update_commits_with_audit(self):
        response = self.client.patch('/api/auth/me/', {'first_name': 'After'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'After')
        self.assertEqual(AuditLog.objects.get(action='UPDATE_PROFILE').actor_id, self.user.pk)

    def test_session_revocation_failure_rolls_back_role_and_profile(self):
        with patch('core.account_services.revoke_user_sessions', side_effect=RuntimeError('session offline')):
            with self.assertRaises(RuntimeError):
                AccountService.update_account(self.user.pk, {
                    'role': CustomUser.Role.MANAGER, 'legacy_manager_id': 123987,
                })
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, CustomUser.Role.USER)
        self.assertFalse(ManagerProfile.objects.filter(user=self.user).exists())

    def test_service_rejects_fields_outside_account_editor(self):
        with self.assertRaises(ValidationError):
            AccountService.update_account(self.user.pk, {'is_superuser': True})
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_superuser)

    def test_player_service_returns_changes_after_one_appointment_check(self):
        manager_user = CustomUser.objects.create_user(
            username='boundary-manager', email='boundary-manager@example.com', role=CustomUser.Role.MANAGER,
        )
        team = Team.objects.create(local_name='Service', team_name='Club', slug='service-club')
        manager = ManagerProfile.objects.create(user=manager_user, team=team, legacy_manager_id=123986)
        player = Player.objects.create(first_name='Before', last_name='Player', team=team, position=1)
        ActiveSlot.objects.create(team=team, player=player, slot_number=1)
        with patch.object(LeagueService, '_assigned_manager', wraps=LeagueService._assigned_manager) as appointment:
            updated, changes = LeagueService.update_player(manager, player.pk, {
                'first_name': 'After', 'status_id': Player.Status.INJURED,
            })
        self.assertEqual(appointment.call_count, 1)
        self.assertEqual(updated.first_name, 'After')
        self.assertEqual(changes['first_name'], {'before': 'Before', 'after': 'After'})
        self.assertEqual(changes['status']['before']['label'], 'Active')
        self.assertEqual(changes['status']['after']['label'], 'Injured')
        self.assertNotIn('last_name', changes)
        self.assertFalse(ActiveSlot.objects.filter(player=player).exists())
