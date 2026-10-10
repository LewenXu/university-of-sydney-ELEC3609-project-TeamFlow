from django.test import TestCase
from django.urls import reverse

from core.models import Announcement, Player, Team


class ServiceIndexTemplateTests(TestCase):
    def test_service_index_uses_template_and_reports_live_counts(self):
        Team.objects.create(local_name="Test", team_name="Club", slug="test-club")
        Player.objects.create(first_name="Casey", last_name="Jones", position_id=Player.Position.WING)
        Announcement.objects.create(title="Visible", body="Published", status=Announcement.Status.PUBLISHED)
        Announcement.objects.create(title="Hidden", body="Draft", status=Announcement.Status.DRAFT)

        response = self.client.get(reverse("service-index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/service_index.html")
        self.assertContains(response, "League data, in open formats.")
        self.assertEqual(response.context["stats"], {"teams": 1, "players": 1, "announcements": 1})
        self.assertContains(response, reverse("league-xml"))
        self.assertContains(response, reverse("league-soap"))
