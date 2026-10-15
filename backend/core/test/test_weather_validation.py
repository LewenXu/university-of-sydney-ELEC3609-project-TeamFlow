import copy
import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.external_api import ExternalWeatherError, MatchdayWeatherService
from core.models import ExternalApiSnapshot
from core.test.test_external_api import VALID_PROVIDER_PAYLOAD


class ProviderResponse:
    def __init__(self, document=None, *, raw=None, status=200):
        self.status = status
        self.body = (
            raw
            if raw is not None
            else json.dumps(document).encode("utf-8")
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit):
        return self.body[:limit]


@override_settings(
    EXTERNAL_WEATHER_CACHE_SECONDS=1800,
    EXTERNAL_API_TIMEOUT_SECONDS=0.2,
)
class WeatherResponseValidationTests(TestCase):
    def assert_rejected(self, response):
        with patch("core.external_api.urlopen", return_value=response):
            with self.assertRaises(ExternalWeatherError):
                MatchdayWeatherService._fetch()

            result = MatchdayWeatherService.get_conditions()

        self.assertFalse(result["available"])
        self.assertFalse(result["cached"])
        self.assertFalse(result["stale"])
        self.assertNotIn("current", result)
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    def test_document_must_be_an_object(self):
        for value in (None, [], "invalid", 123, True):
            with self.subTest(value=value):
                self.assert_rejected(ProviderResponse(value))

    def test_current_must_be_an_object(self):
        for value in (None, [], "invalid", 123, True):
            with self.subTest(value=value):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"] = value

                self.assert_rejected(ProviderResponse(document))

    def test_present_units_must_be_an_object(self):
        for value in (None, [], "invalid", 123, True):
            with self.subTest(value=value):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current_units"] = value

                self.assert_rejected(ProviderResponse(document))

    def test_required_fields_cannot_be_missing(self):
        for field in (*MatchdayWeatherService.CURRENT_FIELDS, "time"):
            with self.subTest(field=field):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                del document["current"][field]

                self.assert_rejected(ProviderResponse(document))

    def test_numeric_fields_reject_invalid_types_and_non_finite_values(self):
        invalid = (
            True,
            False,
            None,
            "22.4",
            [],
            {},
            float("nan"),
            float("inf"),
            float("-inf"),
            10 ** 400,
        )

        for field in MatchdayWeatherService.CURRENT_FIELDS:
            for index, value in enumerate(invalid):
                with self.subTest(field=field, case=index):
                    document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                    document["current"][field] = value

                    self.assert_rejected(ProviderResponse(document))

    def test_precipitation_and_wind_cannot_be_negative(self):
        for field in ("precipitation", "wind_speed_10m"):
            with self.subTest(field=field):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"][field] = -0.1

                self.assert_rejected(ProviderResponse(document))

    def test_day_indicator_requires_zero_or_one_integer(self):
        for value in (-1, 2, 0.5, 1.0):
            with self.subTest(value=value):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"]["is_day"] = value

                self.assert_rejected(ProviderResponse(document))

    def test_weather_code_requires_a_supported_integer(self):
        for value in (-1, 4, 100, 1.0):
            with self.subTest(value=value):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"]["weather_code"] = value

                self.assert_rejected(ProviderResponse(document))

    def test_timestamp_requires_a_bounded_iso_datetime(self):
        invalid = (
            None,
            123,
            True,
            [],
            {},
            "",
            "   ",
            "2026-10-15",
            "2026-02-30T12:00",
            "not-a-time",
            "T" * 65,
        )

        for value in invalid:
            with self.subTest(value=value):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"]["time"] = value

                self.assert_rejected(ProviderResponse(document))

    def test_display_units_require_bounded_non_empty_strings(self):
        for field in MatchdayWeatherService.DEFAULT_UNITS:
            for value in (
                None,
                123,
                True,
                [],
                {},
                "",
                "   ",
                "x" * 33,
            ):
                with self.subTest(field=field, value=value):
                    document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                    document["current_units"][field] = value

                    self.assert_rejected(ProviderResponse(document))

    def test_invalid_json_encoding_and_nesting_are_safe(self):
        bodies = (
            b'{"current":',
            b"\xff",
            b"[" * 2000 + b"]" * 2000,
            b'{"current":{"temperature_2m":' + b"9" * 5000 + b"}}",
        )

        for index, body in enumerate(bodies):
            with self.subTest(case=index):
                self.assert_rejected(ProviderResponse(raw=body))

    @patch("core.external_api.urlopen")
    def test_missing_units_use_defaults_and_normal_data_is_cached(
        self,
        mocked_urlopen,
    ):
        document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
        del document["current_units"]
        mocked_urlopen.return_value = ProviderResponse(document)

        first = MatchdayWeatherService.get_conditions()
        second = MatchdayWeatherService.get_conditions()

        self.assertTrue(first["available"])
        self.assertFalse(first["cached"])
        self.assertEqual(
            first["units"],
            MatchdayWeatherService.DEFAULT_UNITS,
        )
        self.assertTrue(second["cached"])
        mocked_urlopen.assert_called_once()

    def test_empty_or_partial_units_use_defaults(self):
        for units in ({}, {"temperature_2m": " °C "}):
            with self.subTest(units=units):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current_units"] = units

                with patch(
                    "core.external_api.urlopen",
                    return_value=ProviderResponse(document),
                ):
                    result = MatchdayWeatherService._fetch()

                self.assertEqual(
                    result["units"],
                    MatchdayWeatherService.DEFAULT_UNITS,
                )

    def test_supported_weather_codes_and_night_are_accepted(self):
        codes = (
            0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57,
            61, 63, 65, 66, 67, 71, 73, 75, 77,
            80, 81, 82, 85, 86, 95, 96, 97, 99,
        )

        for code in codes:
            with self.subTest(code=code):
                document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
                document["current"]["weather_code"] = code
                document["current"]["is_day"] = 0

                with patch(
                    "core.external_api.urlopen",
                    return_value=ProviderResponse(document),
                ):
                    result = MatchdayWeatherService._fetch()

                self.assertEqual(
                    result["current"]["weather_code"],
                    code,
                )
                self.assertEqual(result["current"]["is_day"], 0)

    def test_bad_provider_data_preserves_expired_snapshot(self):
        original_payload = {
            "current": copy.deepcopy(VALID_PROVIDER_PAYLOAD["current"]),
            "units": copy.deepcopy(VALID_PROVIDER_PAYLOAD["current_units"]),
        }

        snapshot = ExternalApiSnapshot.objects.create(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=MatchdayWeatherService.CACHE_KEY,
            payload=original_payload,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        original_expiry = snapshot.expires_at
        original_fetched_at = snapshot.updated_at

        invalid = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
        invalid["current_units"] = None

        with patch(
            "core.external_api.urlopen",
            return_value=ProviderResponse(invalid),
        ):
            response = APIClient().get("/api/weather/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["available"])
        self.assertTrue(response.data["cached"])
        self.assertTrue(response.data["stale"])
        self.assertEqual(
            response.data["current"],
            original_payload["current"],
        )

        snapshot.refresh_from_db()

        self.assertEqual(snapshot.payload, original_payload)
        self.assertEqual(snapshot.expires_at, original_expiry)
        self.assertEqual(snapshot.updated_at, original_fetched_at)
        self.assertTrue(snapshot.last_error)
        self.assertEqual(ExternalApiSnapshot.objects.count(), 1)

    def test_public_endpoint_handles_malformed_data_without_cache(self):
        document = copy.deepcopy(VALID_PROVIDER_PAYLOAD)
        document["current_units"] = []

        with patch(
            "core.external_api.urlopen",
            return_value=ProviderResponse(document),
        ):
            response = APIClient().get("/api/weather/")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])
        self.assertIn(
            "temporarily unavailable",
            response.data["message"],
        )
        self.assertNotIn("current", response.data)
        self.assertFalse(ExternalApiSnapshot.objects.exists())