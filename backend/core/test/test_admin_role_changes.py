from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from core.models import ActiveSlot, CustomUser, Favourite, ManagerProfile, Player, Team
from core.serializers.users import AdminUserUpdateSerializer


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AdminRoleChangeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.password = 'Account-role!secret274'
        self.admin = CustomUser.objects.create_user(
            username='role-admin', email='role-admin@example.com',
            password=self.password, role=CustomUser.Role.ADMIN, is_staff=True,
        )
        self.fan = CustomUser.objects.create_user(
            username='role-fan', email='role-fan@example.com', password=self.password,
        )
        self.manager = CustomUser.objects.create_user(
            username='role-manager', email='role-manager@example.com',
            password=self.password, role=CustomUser.Role.MANAGER,
        )
        self.team = Team.objects.create(local_name='Role', team_name='Club', slug='role-club')
        self.profile = ManagerProfile.objects.create(
            user=self.manager, legacy_manager_id=91421, team=self.team,
        )
        self.player = Player.objects.create(
            first_name='Keep', last_name='Player', team=self.team, position=1,
        )
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def url(self, user):
        return f'/api/admin/users/{user.id}/'

    def login_as(self, user):
        client = APIClient()
        result = client.post('/api/auth/login/', {
            'identifier': user.email, 'password': self.password,
        }, format='json')
        self.assertEqual(result.status_code, 200)
        return client

    def test_promote_creates_unassigned_manager_and_retains_account_data(self):
        Favourite.objects.create(user=self.fan, team=self.team)
        response = self.client.patch(self.url(self.fan), {
            'role': 'MANAGER', 'legacy_manager_id': 91422, 'phone_number': '0412345678',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['role'], 'MANAGER')
        self.assertEqual(response.data['legacy_manager_id'], 91422)
        self.fan.refresh_from_db()
        self.assertFalse(self.fan.is_staff)
        self.assertFalse(self.fan.is_superuser)
        self.assertIsNone(self.fan.manager_profile.team_id)
        self.assertEqual(self.fan.phone_number, '0412345678')
        self.assertTrue(Favourite.objects.filter(user=self.fan, team=self.team).exists())

    def test_demote_removes_profile_and_appointment_but_preserves_roster(self):
        response = self.client.patch(self.url(self.manager), {'role': 'USER'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['role'], 'USER')
        self.assertIsNone(response.data['legacy_manager_id'])
        self.assertFalse(ManagerProfile.objects.filter(user=self.manager).exists())
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        self.assertTrue(Player.objects.filter(pk=self.player.pk, team=self.team).exists())
        self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertEqual(self.client.get('/api/admin/managers/').status_code, 200)

    def test_role_changes_revoke_old_access_and_refresh_sessions(self):
        for user, data in (
            (self.fan, {'role': 'MANAGER', 'legacy_manager_id': 91422}),
            (self.manager, {'role': 'USER'}),
        ):
            with self.subTest(user=user.pk):
                first = self.login_as(user)
                second = self.login_as(user)
                self.assertEqual(self.client.patch(self.url(user), data, format='json').status_code, 200)
                for client in (first, second):
                    self.assertEqual(client.get('/api/auth/me/').status_code, 401)
                    self.assertEqual(client.post('/api/auth/token/refresh/').status_code, 401)
                fresh = self.login_as(user)
                self.assertEqual(fresh.get('/api/auth/me/').data['role'], data['role'])

    def test_unchanged_role_preserves_existing_manager_id_and_session(self):
        logged_in = self.login_as(self.manager)
        result = self.client.patch(self.url(self.manager), {
            'role': 'MANAGER', 'first_name': 'Edited',
        }, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data['legacy_manager_id'], 91421)
        self.assertEqual(ManagerProfile.objects.get(user=self.manager).team_id, self.team.pk)
        self.assertEqual(logged_in.get('/api/auth/me/').status_code, 200)

    def test_manager_id_validation_is_atomic(self):
        for manager_id in (None, 0, -1, 91421, 2**63):
            with self.subTest(manager_id=manager_id):
                data = {'role': 'MANAGER', 'first_name': 'MustNotSave'}
                if manager_id is not None:
                    data['legacy_manager_id'] = manager_id
                result = self.client.patch(self.url(self.fan), data, format='json')
                self.assertEqual(result.status_code, 400)
                self.fan.refresh_from_db()
                self.assertEqual(self.fan.role, CustomUser.Role.USER)
                self.assertNotEqual(self.fan.first_name, 'MustNotSave')
                self.assertFalse(ManagerProfile.objects.filter(user=self.fan).exists())

    def test_rejects_invalid_roles_and_self_demotion(self):
        for role in ('invalid', True, 99):
            self.assertEqual(self.client.patch(self.url(self.fan), {'role': role}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(self.url(self.admin), {'role': 'USER'}, format='json').status_code, 400)

    def test_manager_id_cannot_be_changed_or_set_on_supporter(self):
        self.assertEqual(self.client.patch(self.url(self.manager), {
            'role': 'MANAGER', 'legacy_manager_id': 91422,
        }, format='json').status_code, 400)
        self.assertEqual(self.client.patch(self.url(self.fan), {
            'legacy_manager_id': 91422,
        }, format='json').status_code, 400)

    def test_public_profile_and_non_admin_cannot_change_roles(self):
        self.client.force_authenticate(self.fan)
        self.assertEqual(self.client.patch(self.url(self.manager), {'role': 'USER'}, format='json').status_code, 403)
        response = self.client.patch('/api/auth/me/', {'role': 'MANAGER', 'legacy_manager_id': 91422}, format='json')
        self.assertEqual(response.status_code, 200)
        self.fan.refresh_from_db()
        self.assertEqual(self.fan.role, CustomUser.Role.USER)
        self.assertFalse(ManagerProfile.objects.filter(user=self.fan).exists())

    def test_id_taken_after_validation_rejects_promotion_without_partial_write(self):
        serializer = AdminUserUpdateSerializer(self.fan, data={
            'role': 'MANAGER', 'legacy_manager_id': 91422,
        }, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        rival = CustomUser.objects.create_user(
            username='rival-role', email='rival-role@example.com', role=CustomUser.Role.MANAGER,
        )
        ManagerProfile.objects.create(user=rival, legacy_manager_id=91422)
        with self.assertRaises(ValidationError):
            serializer.save()
        self.fan.refresh_from_db()
        self.assertEqual(self.fan.role, CustomUser.Role.USER)

    def test_audit_failure_rolls_back_role_profile_appointment_and_sessions(self):
        for user, data in (
            (self.fan, {'role': 'MANAGER', 'legacy_manager_id': 91422}),
            (self.manager, {'role': 'USER'}),
        ):
            with self.subTest(user=user.pk):
                logged_in = self.login_as(user)
                old_role = user.role
                with patch('administration_panel.views.users.audit', side_effect=RuntimeError('audit offline')):
                    with self.assertRaises(RuntimeError):
                        self.client.patch(self.url(user), data, format='json')
                user.refresh_from_db()
                self.assertEqual(user.role, old_role)
                self.assertEqual(ManagerProfile.objects.filter(user=user).exists(), old_role == CustomUser.Role.MANAGER)
                self.assertEqual(logged_in.get('/api/auth/me/').status_code, 200)
                self.assertEqual(ManagerProfile.objects.get(user=self.manager).team_id, self.team.id)
                self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())


    def test_supporter_can_become_website_admin_but_not_superuser(self):
        old_session = self.login_as(self.fan)
        result = self.client.patch(self.url(self.fan), {
            'role': 'ADMIN', 'is_superuser': True,
        }, format='json')
        self.assertEqual(result.status_code, 200)
        self.fan.refresh_from_db()
        self.assertTrue(self.fan.is_staff)
        self.assertFalse(self.fan.is_superuser)
        self.assertEqual(old_session.get('/api/auth/me/').status_code, 401)
        new_session = APIClient()
        self.assertEqual(new_session.post('/api/auth/login/', {
            'identifier': self.fan.email, 'password': self.password,
        }, format='json').status_code, 403)
        self.assertEqual(new_session.post('/api/admin/auth/login/', {
            'identifier': self.fan.email, 'password': self.password,
        }, format='json').status_code, 200)
        self.assertEqual(new_session.get('/api/admin/users/').status_code, 200)
        self.assertEqual(self.client.get(self.url(self.fan)).data['role'], 'ADMIN')

    def test_manager_promotion_to_admin_preserves_club_and_clears_profile(self):
        result = self.client.patch(self.url(self.manager), {'role': 'ADMIN'}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.data['is_staff'])
        self.assertIsNone(result.data['legacy_manager_id'])
        self.assertFalse(ManagerProfile.objects.filter(user=self.manager).exists())
        self.assertTrue(Player.objects.filter(pk=self.player.pk, team=self.team).exists())
        self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())

    def test_other_admin_can_be_demoted_to_supporter_or_manager(self):
        for role in ('USER', 'MANAGER'):
            target = CustomUser.objects.create_user(
                username='other-admin-' + role, email=role + '@example.com',
                role=CustomUser.Role.ADMIN, is_staff=True,
            )
            body = {'role': role}
            if role == 'MANAGER':
                body['legacy_manager_id'] = 91429
            result = self.client.patch(self.url(target), body, format='json')
            self.assertEqual(result.status_code, 200)
            target.refresh_from_db()
            self.assertFalse(target.is_staff)
            self.assertEqual(target.role, CustomUser.Role[role])
            self.assertEqual(ManagerProfile.objects.filter(user=target).exists(), role == 'MANAGER')

    def test_self_role_change_or_deactivation_is_rejected(self):
        for data in ({'role': 'USER'}, {'role': 'MANAGER', 'legacy_manager_id': 91429}, {'is_active': False}):
            self.assertEqual(self.client.patch(self.url(self.admin), data, format='json').status_code, 400)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(self.admin.role, CustomUser.Role.ADMIN)

    def test_superusers_remain_outside_the_website_panel(self):
        developer = CustomUser.objects.create_superuser(
            username='developer', email='developer@example.com', password=self.password,
        )
        self.assertEqual(self.client.get(self.url(developer)).status_code, 404)
        self.assertEqual(self.client.patch(self.url(developer), {'role': 'USER'}, format='json').status_code, 403)
        accounts = self.client.get('/api/admin/users/?role=ADMIN').data['results']
        self.assertNotIn(developer.pk, [user['id'] for user in accounts])
        self.assertIn(self.admin.pk, [user['id'] for user in accounts])

    def test_stale_admin_authority_is_rechecked_inside_transaction(self):
        CustomUser.objects.filter(pk=self.admin.pk).update(role=CustomUser.Role.USER, is_staff=False)
        # force_authenticate intentionally retains the stale in-memory actor.
        response = self.client.patch(self.url(self.fan), {'role': 'ADMIN'}, format='json')
        self.assertEqual(response.status_code, 403)
        self.fan.refresh_from_db()
        self.assertEqual(self.fan.role, CustomUser.Role.USER)
