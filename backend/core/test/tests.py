from xml.etree import ElementTree as ET

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from core.models import ActiveSlot, CustomUser, ManagerProfile, Player, Team


class PlatformFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", reset_passwords=True, verbosity=0)

    def setUp(self):
        self.client = APIClient()

    def test_public_home_and_team_directory_are_available_without_authentication(self):
        home = self.client.get("/api/home/")
        teams = self.client.get("/api/teams/?q=Eels")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.data["stats"]["teams"], 7)
        self.assertEqual(len(home.data["featured_teams"]), 7)
        self.assertEqual(teams.status_code, 200)
        self.assertEqual(teams.data[0]["slug"], "ultimo-eels")

    def test_supporter_registration_issues_http_only_tokens(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "newfan",
                "email": "newfan@example.com",
                "first_name": "New",
                "last_name": "Fan",
                "password": "A-strong-passphrase-2026",
                "password_confirm": "A-strong-passphrase-2026",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["role"], "USER")
        self.assertTrue(response.cookies["access_token"]["httponly"])
        self.assertTrue(response.cookies["refresh_token"]["httponly"])

    def test_original_manager_id_can_authenticate(self):
        response = self.client.post(
            "/api/auth/login/",
            {"identifier": "12345", "password": "Manager@123"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role"], "MANAGER")
        self.assertEqual(response.data["legacy_manager_id"], 12345)
        refresh = self.client.post("/api/auth/token/refresh/", {}, format="json")
        self.assertEqual(refresh.status_code, 200)
        self.assertIn("access_token", refresh.cookies)

    def test_public_login_rejects_administrator(self):
        response = self.client.post(
            "/api/auth/login/",
            {"identifier": "admin@teamflow.demo", "password": "Admin@12345"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_manager_returns_active_player_to_waitlist_without_deleting_player(self):
        manager_user = CustomUser.objects.get(email="manager12345@teamflow.demo")
        player = Player.objects.get(pk=1)
        self.assertTrue(ActiveSlot.objects.filter(player=player).exists())
        self.client.force_authenticate(manager_user)

        response = self.client.post(f"/api/manager/players/{player.id}/waitlist/", {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Player.objects.filter(pk=player.id, team_id=1).exists())
        self.assertFalse(ActiveSlot.objects.filter(player=player).exists())

    def test_manager_slot_assignment_enforces_five_slot_domain(self):
        manager_user = CustomUser.objects.get(email="manager12345@teamflow.demo")
        self.client.force_authenticate(manager_user)
        invalid = self.client.post(
            "/api/manager/lineup/", {"player_id": 6, "slot_number": 6}, format="json"
        )
        valid = self.client.post(
            "/api/manager/lineup/", {"player_id": 6, "slot_number": 5}, format="json"
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(valid.status_code, 400)
        self.assertEqual(ActiveSlot.objects.get(team_id=1, slot_number=5).player_id, 5)
        self.client.post("/api/manager/players/5/waitlist/", {}, format="json")
        valid = self.client.post(
            "/api/manager/lineup/", {"player_id": 6, "slot_number": 5}, format="json"
        )
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(ActiveSlot.objects.get(team_id=1, slot_number=5).player_id, 6)

    def test_favourite_add_is_idempotent_and_remove_is_explicit(self):
        user = CustomUser.objects.get(email="fan@teamflow.demo")
        self.client.force_authenticate(user)
        first = self.client.post("/api/favourites/1/", {}, format="json")
        second = self.client.post("/api/favourites/1/", {}, format="json")
        self.assertTrue(first.data["is_favourite"])
        self.assertTrue(second.data["is_favourite"])
        removed = self.client.delete("/api/favourites/1/")
        self.assertFalse(removed.data["is_favourite"])

    def test_xml_and_soap_services_are_well_formed(self):
        xml_response = self.client.get("/services/league.xml")
        soap_response = self.client.get("/services/league.soap")
        self.assertEqual(xml_response.status_code, 200)
        self.assertEqual(ET.fromstring(xml_response.content).tag, "league")
        envelope = ET.fromstring(soap_response.content)
        self.assertTrue(envelope.tag.endswith("Envelope"))


class TransactionalAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", reset_passwords=True, verbosity=0)

    def test_team_has_at_most_one_manager(self):
        team = Team.objects.get(pk=1)
        other = ManagerProfile.objects.get(legacy_manager_id=912)
        other.team = team
        with self.assertRaises(Exception):
            other.save()
