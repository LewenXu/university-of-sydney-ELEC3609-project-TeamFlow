import csv
import io
import json

from django.test import TestCase
from rest_framework.test import APIClient

from core.models import AuditLog, CustomUser


class AuditCsvExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username='csv-admin', email='csv-admin@example.com', role=CustomUser.Role.ADMIN, is_staff=True,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def read_export(self, response):
        self.assertEqual(response.status_code, 200)
        content = b''.join(response.streaming_content)
        self.assertTrue(content.startswith(b'\xef\xbb\xbf'))
        return list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))

    def test_all_records_ignore_list_filters_and_pagination(self):
        events = [AuditLog.objects.create(action='TEST', entity_type='USER', entity_id=str(i)) for i in range(45)]
        response = self.client.get('/api/admin/audit/export/?page=2&page_size=1&q=missing&action=LOGIN')
        rows = self.read_export(response)
        self.assertEqual(len(rows), 46)
        self.assertEqual([row[4] for row in rows[1:]], [event.entity_id for event in reversed(events)])
        self.assertEqual(rows[0], ['Timestamp', 'Actor', 'Action', 'Entity', 'Entity ID', 'Details', 'IP address'])
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="teamflow-audit-all.csv"')
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_full_nested_unicode_details_and_csv_special_characters(self):
        details = {'before': {'name': '陈, "球员"\n第二行'}, 'after': ['x' * 2000, 12, True]}
        self.admin.first_name = 'Chen, "Tingrui"'
        self.admin.save()
        AuditLog.objects.create(actor=self.admin, action='UPDATE', entity_type='PLAYER', details=details)
        rows = self.read_export(self.client.get('/api/admin/audit/export/'))
        self.assertEqual(rows[1][1], self.admin.display_name)
        self.assertEqual(json.loads(rows[1][5]), details)
        self.assertEqual(rows[1][6], '')

    def test_formula_prefixes_are_text_and_null_actor_is_system(self):
        self.admin.first_name = '=SUM(1,2)'
        self.admin.save()
        AuditLog.objects.create(actor=self.admin, action=' +1', entity_type='@USER', entity_id='\t=1')
        AuditLog.objects.create(action='TEST', entity_type='USER')
        rows = self.read_export(self.client.get('/api/admin/audit/export/'))
        self.assertEqual(rows[1][1], 'System')
        self.assertEqual(rows[1][5], '{}')
        self.assertEqual(rows[2][1:5], ["'=SUM(1,2)", "' +1", "'@USER", "'\t=1"])

    def test_new_events_after_request_are_excluded(self):
        AuditLog.objects.create(action='BEFORE', entity_type='USER')
        response = self.client.get('/api/admin/audit/export/')
        AuditLog.objects.create(action='AFTER', entity_type='USER')
        rows = self.read_export(response)
        self.assertEqual([row[2] for row in rows[1:]], ['BEFORE'])

    def test_empty_export_remains_empty_if_event_arrives_later(self):
        response = self.client.get('/api/admin/audit/export/')
        AuditLog.objects.create(action='AFTER', entity_type='USER')
        self.assertEqual(len(self.read_export(response)), 1)

    def test_export_does_not_query_each_actor_separately(self):
        for _ in range(5):
            AuditLog.objects.create(actor=self.admin, action='TEST', entity_type='USER')
        with self.assertNumQueries(2):
            self.read_export(self.client.get('/api/admin/audit/export/'))

    def test_only_active_platform_administrators_can_export(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get('/api/admin/audit/export/').status_code, [401, 403])
        for role, staff, active in [(CustomUser.Role.USER, False, True), (CustomUser.Role.MANAGER, False, True), (CustomUser.Role.ADMIN, False, True), (CustomUser.Role.ADMIN, True, False)]:
            with self.subTest(role=role, staff=staff, active=active):
                user = CustomUser.objects.create_user(username=f'{role}-{staff}-{active}', email=f'{role}-{staff}-{active}@example.com', role=role, is_staff=staff, is_active=active)
                self.client.force_authenticate(user)
                self.assertEqual(self.client.get('/api/admin/audit/export/').status_code, 403)

    def test_filtered_export_includes_every_match_only(self):
        for index in range(26):
            AuditLog.objects.create(action='ADMIN_UPDATE', entity_type='PLAYER', entity_id=str(index))
        AuditLog.objects.create(action='LOGIN', entity_type='USER')
        rows = self.read_export(self.client.get('/api/admin/audit/export/?scope=filtered&q=PLAYER&action=ADMIN&page=2'))
        self.assertEqual(len(rows), 27)
        self.assertTrue(all(row[3] == 'PLAYER' for row in rows[1:]))

    def test_page_export_matches_filtered_list_page(self):
        for index in range(26):
            AuditLog.objects.create(action='ADMIN_UPDATE', entity_type='PLAYER', entity_id=str(index))
        AuditLog.objects.create(action='LOGIN', entity_type='USER')
        params = {'q': 'PLAYER', 'action': 'ADMIN', 'page': 2, 'page_size': 5}
        listing = self.client.get('/api/admin/audit/', params).json()
        rows = self.read_export(self.client.get('/api/admin/audit/export/', {**params, 'scope': 'page'}))
        self.assertEqual([row[4] for row in rows[1:]], [event['entity_id'] for event in listing['results']])
        self.assertEqual(len(rows), 6)

    def test_empty_filtered_export_and_invalid_scope(self):
        AuditLog.objects.create(action='LOGIN', entity_type='USER')
        rows = self.read_export(self.client.get('/api/admin/audit/export/?scope=filtered&q=missing'))
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.client.get('/api/admin/audit/export/?scope=invalid').status_code, 400)

    def test_account_update_records_actual_changes_without_credentials(self):
        user = CustomUser.objects.create_user(username='edited', email='edited@example.com', first_name='Before')
        response = self.client.patch(f'/api/admin/users/{user.pk}/', {
            'first_name': 'After', 'role': 'ADMIN', 'last_name': '',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        event = AuditLog.objects.get(action='ADMIN_USER_UPDATE')
        self.assertEqual(event.details, {'changes': {
            'first_name': {'before': 'Before', 'after': 'After'},
            'role': {'before': 'Supporter', 'after': 'Administrator'},
        }})
        self.assertNotIn('password', json.dumps(event.details))

    def test_team_update_records_values_and_omits_unchanged_fields(self):
        from core.models import Team
        team = Team.objects.create(local_name='Old', team_name='Club', slug='old-club')
        response = self.client.patch(f'/api/admin/teams/{team.pk}/', {'local_name': 'New', 'description': 'Updated', 'team_name': 'Club'}, format='json')
        self.assertEqual(response.status_code, 200)
        changes = AuditLog.objects.get(action='ADMIN_TEAM_UPDATE').details['changes']
        self.assertEqual(changes, {
            'local_name': {'before': 'Old', 'after': 'New'},
            'description': {'before': '', 'after': 'Updated'},
        })
