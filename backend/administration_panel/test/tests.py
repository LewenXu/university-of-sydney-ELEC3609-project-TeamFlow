from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from core.models import Announcement, AuditLog, CustomUser, Team


class AdministrationApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", reset_passwords=True, verbosity=0)

    def setUp(self):
        self.client = APIClient()
        self.admin = CustomUser.objects.get(email="admin@teamflow.demo")

    def test_independent_admin_login_requires_staff_role(self):
        supporter = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "fan@teamflow.demo", "password": "Fan@12345"},
            format="json",
        )
        administrator = self.client.post(
            "/api/admin/auth/login/",
            {"identifier": "admin@teamflow.demo", "password": "Admin@12345"},
            format="json",
        )
        self.assertEqual(supporter.status_code, 403)
        self.assertEqual(administrator.status_code, 200)
        self.assertTrue(administrator.data["is_staff"])

    def test_admin_dashboard_and_paginated_tables(self):
        self.client.force_authenticate(self.admin)
        dashboard = self.client.get("/api/admin/dashboard/")
        teams = self.client.get("/api/admin/teams/?page_size=5")
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data["stats"]["teams"], 7)
        self.assertEqual(teams.status_code, 200)
        self.assertEqual(len(teams.data["results"]), 5)
        self.assertEqual(teams.data["count"], 7)

    def test_admin_mutation_creates_audit_evidence(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch("/api/admin/teams/1/", {"status": "INACTIVE"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Team.objects.get(pk=1).status, Team.Status.INACTIVE)
        self.assertTrue(AuditLog.objects.filter(action="ADMIN_TEAM_UPDATE", entity_id="1").exists())

    def test_published_announcement_reaches_public_api(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post(
            "/api/admin/announcements/",
            {"title": "Test bulletin", "body": "Visible public content.", "status": "PUBLISHED"},
            format="json",
        )
        self.client.force_authenticate(None)
        public = self.client.get("/api/announcements/")
        self.assertEqual(created.status_code, 201)
        self.assertTrue(any(item["title"] == "Test bulletin" for item in public.data))
