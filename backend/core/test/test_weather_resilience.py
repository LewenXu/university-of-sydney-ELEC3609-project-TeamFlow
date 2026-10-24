import copy
from datetime import timedelta
from http.client import BadStatusLine, IncompleteRead
from unittest.mock import Mock, patch

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from core.external_api import MatchdayWeatherService
from core.models import ExternalApiRefreshLease, ExternalApiSnapshot
from core.test.test_external_api import FakeResponse, VALID_PROVIDER_PAYLOAD


class WeatherResilienceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.payload = {
            "current": copy.deepcopy(VALID_PROVIDER_PAYLOAD["current"]),
            "units": copy.deepcopy(VALID_PROVIDER_PAYLOAD["current_units"]),
        }

    def snapshot(self, payload, *, fresh=True):
        return ExternalApiSnapshot.objects.create(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=MatchdayWeatherService.CACHE_KEY,
            payload=payload,
            expires_at=timezone.now() + timedelta(minutes=10 if fresh else -10),
        )

    def test_broken_http_response_is_non_fatal_with_and_without_cache(self):
        for has_cache in (False, True):
            for phase in ("connect", "read"):
                for error in (
                    IncompleteRead(b"partial", 100),
                    BadStatusLine("bad status"),
                ):
                    with self.subTest(
                        cache=has_cache, phase=phase, error=type(error),
                    ):
                        ExternalApiSnapshot.objects.all().delete()
                        ExternalApiRefreshLease.objects.all().delete()
                        snapshot = (
                            self.snapshot(self.payload, fresh=False)
                            if has_cache else None
                        )
                        response = FakeResponse(VALID_PROVIDER_PAYLOAD)
                        if phase == "read":
                            response.read = Mock(side_effect=error)
                        with patch(
                            "core.external_api.urlopen",
                            side_effect=error if phase == "connect" else None,
                            return_value=response,
                        ) as provider:
                            result = self.client.get("/api/weather/")
                            # The short failure cooldown also applies to protocol errors.
                            again = self.client.get("/api/weather/")
                        self.assertEqual(result.status_code, 200)
                        self.assertEqual(again.status_code, 200)
                        self.assertEqual(result.data["available"], has_cache)
                        self.assertEqual(result.data["stale"], has_cache)
                        self.assertEqual(result.data["cached"], has_cache)
                        provider.assert_called_once()
                        if snapshot:
                            snapshot.refresh_from_db()
                            self.assertEqual(snapshot.payload, self.payload)
                            self.assertTrue(snapshot.last_error)
                            self.assertEqual(
                                result.data["current"], self.payload["current"],
                            )
                        else:
                            self.assertNotIn("current", result.data)
                            self.assertFalse(ExternalApiSnapshot.objects.exists())
                        self.assertEqual(
                            self.client.get("/api/home/").status_code, 200,
                        )

    def test_invalid_fresh_cache_is_replaced_only_by_valid_provider_data(self):
        for payload in (
            [], "damaged", {}, {"current": {}}, {**self.payload, "units": []},
        ):
            with self.subTest(payload=payload):
                ExternalApiSnapshot.objects.all().delete()
                snapshot = self.snapshot(payload)
                with patch(
                    "core.external_api.urlopen",
                    return_value=FakeResponse(VALID_PROVIDER_PAYLOAD),
                ) as provider:
                    result = self.client.get("/api/weather/")
                self.assertEqual(result.status_code, 200)
                self.assertTrue(result.data["available"])
                self.assertFalse(result.data["cached"])
                snapshot.refresh_from_db()
                self.assertEqual(snapshot.payload, self.payload)
                provider.assert_called_once()
                self.assertEqual(ExternalApiSnapshot.objects.count(), 1)

    def test_invalid_cache_is_not_served_when_provider_fails(self):
        snapshot = self.snapshot({"current": {"temperature_2m": "corrupt"}})
        with patch(
            "core.external_api.urlopen",
            side_effect=IncompleteRead(b"broken", 50),
        ):
            result = self.client.get("/api/weather/")
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.data["available"])
        self.assertNotIn("current", result.data)
        snapshot.refresh_from_db()
        self.assertEqual(
            snapshot.payload, {"current": {"temperature_2m": "corrupt"}},
        )

    def test_invalid_cache_is_not_served_during_another_refresh(self):
        self.snapshot(["invalid cache"])
        token = MatchdayWeatherService._acquire_refresh()
        with patch("core.external_api.urlopen") as provider:
            result = self.client.get("/api/weather/")
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.data["available"])
        self.assertEqual(ExternalApiRefreshLease.objects.get().owner, token)
        provider.assert_not_called()

    def test_valid_legacy_cache_uses_default_units_without_provider_call(self):
        self.snapshot({"current": self.payload["current"]})
        with patch("core.external_api.urlopen") as provider:
            result = self.client.get("/api/weather/")
        self.assertTrue(result.data["available"])
        self.assertTrue(result.data["cached"])
        self.assertEqual(result.data["units"], MatchdayWeatherService.DEFAULT_UNITS)
        provider.assert_not_called()

    def test_observation_time_includes_sydney_dst_and_preserves_explicit_offsets(self):
        for timestamp, expected in (
            ("2026-10-24T12:00", "2026-10-24T12:00:00+11:00"),
            ("2026-07-24T12:00", "2026-07-24T12:00:00+10:00"),
            ("2026-10-24T01:00+00:00", "2026-10-24T01:00:00+00:00"),
        ):
            with self.subTest(timestamp=timestamp):
                ExternalApiSnapshot.objects.all().delete()
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"]["time"] = timestamp
                with patch(
                    "core.external_api.urlopen", return_value=FakeResponse(document),
                ) as provider:
                    first = self.client.get("/api/weather/")
                    cached = self.client.get("/api/weather/")
                self.assertEqual(first.data["observed_at"], expected)
                self.assertEqual(cached.data["observed_at"], expected)
                self.assertFalse(first.data["cached"])
                self.assertTrue(cached.data["cached"])
                provider.assert_called_once()
