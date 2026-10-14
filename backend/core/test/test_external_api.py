import json
from datetime import timedelta
from unittest.mock import patch
from urllib.error import URLError

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.external_api import MatchdayWeatherService
from core.models import ExternalApiSnapshot


VALID_PROVIDER_PAYLOAD = {
    "current": {
        "time": "2026-10-08T12:00",
        "temperature_2m": 22.4,
        "apparent_temperature": 21.8,
        "precipitation": 0.0,
        "weather_code": 1,
        "wind_speed_10m": 12.5,
        "is_day": 1,
    },
    "current_units": {
        "temperature_2m": "°C",
        "apparent_temperature": "°C",
        "precipitation": "mm",
        "wind_speed_10m": "km/h",
    },
}


class FakeResponse:
    status = 200

    def __init__(self, document):
        self.body = json.dumps(document).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _limit):
        return self.body


@override_settings(EXTERNAL_WEATHER_CACHE_SECONDS=1800, EXTERNAL_API_TIMEOUT_SECONDS=0.2)
class MatchdayWeatherServiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("core.external_api.urlopen")
    def test_success_is_persisted_and_returned(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse(VALID_PROVIDER_PAYLOAD)

        result = MatchdayWeatherService.get_conditions()

        self.assertTrue(result["available"])
        self.assertFalse(result["cached"])
        self.assertFalse(result["stale"])
        self.assertEqual(result["provider"], "Open-Meteo")
        self.assertEqual(result["current"]["temperature_2m"], 22.4)
        snapshot = ExternalApiSnapshot.objects.get(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=MatchdayWeatherService.CACHE_KEY,
        )
        self.assertEqual(snapshot.payload["current"]["weather_code"], 1)
        self.assertGreater(snapshot.expires_at, timezone.now())

    @patch("core.external_api.urlopen")
    def test_fresh_snapshot_prevents_duplicate_provider_call(self, mocked_urlopen):
        ExternalApiSnapshot.objects.create(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=MatchdayWeatherService.CACHE_KEY,
            payload={
                "current": VALID_PROVIDER_PAYLOAD["current"],
                "units": VALID_PROVIDER_PAYLOAD["current_units"],
            },
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        first = MatchdayWeatherService.get_conditions()
        second = MatchdayWeatherService.get_conditions()

        self.assertTrue(first["cached"])
        self.assertTrue(second["cached"])
        mocked_urlopen.assert_not_called()

    @patch("core.external_api.urlopen", side_effect=URLError("offline"))
    def test_provider_failure_uses_expired_snapshot(self, mocked_urlopen):
        snapshot = ExternalApiSnapshot.objects.create(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=MatchdayWeatherService.CACHE_KEY,
            payload={
                "current": VALID_PROVIDER_PAYLOAD["current"],
                "units": VALID_PROVIDER_PAYLOAD["current_units"],
            },
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        fetched_at = snapshot.updated_at

        result = MatchdayWeatherService.get_conditions()

        self.assertTrue(result["available"])
        self.assertTrue(result["cached"])
        self.assertTrue(result["stale"])
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.updated_at, fetched_at)
        self.assertTrue(snapshot.last_error)
        mocked_urlopen.assert_called_once()

    @patch("core.external_api.urlopen", side_effect=TimeoutError("timeout"))
    def test_provider_failure_without_cache_is_non_fatal(self, _mocked_urlopen):
        result = MatchdayWeatherService.get_conditions()

        self.assertFalse(result["available"])
        self.assertFalse(result["cached"])
        self.assertIn("temporarily unavailable", result["message"])
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    @patch("core.external_api.urlopen")
    def test_malformed_provider_payload_is_rejected_safely(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse({"current": {"temperature_2m": "warm"}})

        result = MatchdayWeatherService.get_conditions()

        self.assertFalse(result["available"])
        self.assertNotIn("error", result)

    @patch("core.external_api.urlopen")
    def test_public_endpoint_exposes_attribution_and_cache_metadata(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse(VALID_PROVIDER_PAYLOAD)

        response = self.client.get("/api/weather/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["available"])
        self.assertEqual(response.data["attribution"]["label"], "Weather data by Open-Meteo")
        self.assertIn("expires_at", response.data)
