"""Failure-boundary regression tests for APIs, feeds and schema lifecycle hooks."""
import copy
import json
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree as ET

from django.apps import apps
from django.db import IntegrityError, connection
from django.db.migrations.loader import MigrationLoader
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.exceptions import TokenError

from core.apps import seed_reference_values
from core.external_api import MatchdayWeatherService
from core.models import ActiveSlot, AuditLog, CustomUser, ExternalApiSnapshot, ManagerProfile, Player, Team
from core.test.test_external_api import FakeResponse, VALID_PROVIDER_PAYLOAD


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class ApiFailureBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.supporter = CustomUser.objects.create_user(
            username="boundaryfan", email="boundaryfan@example.com", password="Boundary!phrase-73",
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="boundarymanager", email="boundarymanager@example.com",
            password="Boundary!phrase-73", role=CustomUser.Role.MANAGER,
        )
        cls.team = Team.objects.create(local_name="Boundary", team_name="Owls", slug="boundary-owls")
        cls.open_team = Team.objects.create(local_name="Open", team_name="Owls", slug="open-owls")
        cls.manager = ManagerProfile.objects.create(user=cls.manager_user, legacy_manager_id=99101, team=cls.team)
        cls.player = Player.objects.create(first_name="Existing", last_name="Player", position_id=Player.Position.WING, team=cls.team)
        ActiveSlot.objects.create(team=cls.team, player=cls.player, slot_number=1)

    def setUp(self):
        self.client = APIClient()

    def test_login_token_issuance_failure_returns_forbidden_without_cookies_or_success_audit(self):
        with patch("core.api.auth.set_auth_cookies", side_effect=TokenError("Account became inactive")):
            response = self.client.post("/api/auth/login/", {"identifier": self.supporter.email, "password": "Boundary!phrase-73"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("access_token", response.cookies)
        self.assertNotIn("refresh_token", response.cookies)
        self.assertFalse(AuditLog.objects.filter(action="LOGIN").exists())

    def test_malformed_bearer_logout_clears_browser_cookies_without_mutating_accounts(self):
        before = CustomUser.objects.count()
        response = self.client.post("/api/auth/logout/", {}, format="json", HTTP_AUTHORIZATION="Bearer too many pieces")
        self.assertEqual(response.status_code, 205)
        self.assertEqual(response.cookies["access_token"]["max-age"], 0)
        self.assertEqual(response.cookies["refresh_token"]["max-age"], 0)
        self.assertEqual(CustomUser.objects.count(), before)
        self.assertFalse(AuditLog.objects.filter(action="LOGOUT").exists())

    def test_remove_favourite_for_unknown_team_returns_not_found(self):
        self.client.force_authenticate(self.supporter)
        response = self.client.delete("/api/favourites/99999999/")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(AuditLog.objects.filter(action="FAVOURITE_REMOVE").exists())

    def test_manager_claim_rejects_non_integer_identifiers_without_changing_appointment(self):
        self.client.force_authenticate(self.manager_user)
        for value in (True, False, None, 1.5, "1.5", "bad", [], {}):
            with self.subTest(value=value):
                response = self.client.post("/api/manager/team/", {"action": "assign", "team_id": value}, format="json")
                self.assertEqual(response.status_code, 400)
                self.manager.refresh_from_db()
                self.assertEqual(self.manager.team_id, self.team.pk)
        self.assertFalse(AuditLog.objects.filter(action="MANAGER_ASSIGN").exists())

    def test_manager_appointment_integrity_race_returns_conflict_and_preserves_existing_appointment(self):
        self.client.force_authenticate(self.manager_user)
        before = self.manager.appointed_at
        with patch("core.views.managers.LeagueService.assign_manager_to_team", side_effect=IntegrityError("competing appointment")):
            response = self.client.post("/api/manager/team/", {"action": "assign", "team_id": self.open_team.pk}, format="json")
        self.assertEqual(response.status_code, 409)
        self.manager.refresh_from_db()
        self.assertEqual((self.manager.team_id, self.manager.appointed_at), (self.team.pk, before))
        self.assertFalse(AuditLog.objects.filter(action="MANAGER_ASSIGN").exists())

    def test_lineup_integrity_race_returns_conflict_without_deleting_existing_slot(self):
        self.client.force_authenticate(self.manager_user)
        before = list(ActiveSlot.objects.values_list("pk", "team_id", "player_id", "slot_number"))
        with patch("core.views.managers.LeagueService.assign_active_slot", side_effect=IntegrityError("competing lineup")):
            response = self.client.post("/api/manager/lineup/", {"player_id": self.player.pk, "slot_number": 2}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(list(ActiveSlot.objects.values_list("pk", "team_id", "player_id", "slot_number")), before)
        self.assertFalse(AuditLog.objects.filter(action="LINEUP_ASSIGN").exists())

    def test_xml_and_soap_preserve_all_five_empty_and_occupied_slots(self):
        for endpoint in ("/services/league.xml", "/services/league.soap"):
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)
                self.assertEqual(response.status_code, 200)
                document = ET.fromstring(response.content)
                team = next(node for node in document.iter("team") if node.attrib["id"] == str(self.team.pk))
                slots = team.findall("activeTeam/slot")
                self.assertEqual([node.attrib["number"] for node in slots], ["1", "2", "3", "4", "5"])
                self.assertEqual(slots[0].find("player").attrib["id"], str(self.player.pk))
                self.assertTrue(all(node.find("player") is None for node in slots[1:]))
                empty = next(node for node in document.iter("team") if node.attrib["id"] == str(self.open_team.pk))
                self.assertEqual(len(empty.findall("activeTeam/slot")), 5)
                self.assertEqual(empty.findall("activeTeam/slot/player"), [])


class WeatherValidationBoundaryTests(TestCase):
    def assert_rejected(self, provider_response):
        with patch("core.external_api.urlopen", return_value=provider_response):
            response = APIClient().get("/api/weather/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])
        self.assertNotIn("current", response.data)
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    def test_non_success_provider_status_is_not_cached_or_exposed(self):
        provider = FakeResponse(VALID_PROVIDER_PAYLOAD)
        provider.status = 503
        self.assert_rejected(provider)

    def test_oversized_provider_body_is_rejected_before_json_decode(self):
        provider = FakeResponse(VALID_PROVIDER_PAYLOAD)
        provider.body = b"x" * (MatchdayWeatherService.MAX_RESPONSE_BYTES + 1)
        self.assert_rejected(provider)

    def test_complete_payload_with_invalid_numeric_measurement_is_rejected(self):
        payload = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
        payload["current"]["temperature_2m"] = "warm"
        self.assert_rejected(FakeResponse(payload))

    def test_complete_payload_with_non_string_timestamp_is_rejected(self):
        payload = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
        payload["current"]["time"] = 123456
        self.assert_rejected(FakeResponse(payload))


class ReferenceSeedLifecycleTests(TestCase):
    def test_reference_seed_does_nothing_for_historical_schema_without_reference_models(self):
        historical = MigrationLoader(connection).project_state([("core", "0002_external_weather_snapshot")]).apps
        with self.assertNumQueries(0):
            seed_reference_values(sender=SimpleNamespace(apps=historical), using="default")

    def test_reference_seed_does_not_query_tables_not_created_yet(self):
        for existing in ([], ["core_positiontype"], ["core_playerstatus"]):
            with self.subTest(existing=existing), patch.object(connection.introspection, "table_names", return_value=existing):
                with self.assertNumQueries(0):
                    seed_reference_values(sender=SimpleNamespace(apps=apps), using="default", apps=apps)
