import json
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone

from .models import ExternalApiSnapshot


class ExternalWeatherError(Exception):
    """A safe boundary error for the optional weather provider."""


class MatchdayWeatherService:
    PROVIDER = "open-meteo"
    CACHE_KEY = "sydney-matchday-current"
    LOCATION = "Sydney, NSW"
    ENDPOINT = "https://api.open-meteo.com/v1/forecast"
    MAX_RESPONSE_BYTES = 64 * 1024
    CURRENT_FIELDS = (
        "temperature_2m",
        "apparent_temperature",
        "precipitation",
        "weather_code",
        "wind_speed_10m",
        "is_day",
    )

    @classmethod
    def get_conditions(cls):
        now = timezone.now()
        snapshot = ExternalApiSnapshot.objects.filter(
            provider=cls.PROVIDER,
            cache_key=cls.CACHE_KEY,
        ).first()

        if snapshot and snapshot.expires_at > now and snapshot.payload:
            return cls._response(snapshot, cached=True, stale=False)

        try:
            payload = cls._fetch()
        except ExternalWeatherError:
            if snapshot and snapshot.payload:
                snapshot.last_error = "The provider was unavailable during the latest refresh."
                snapshot.save(update_fields=["last_error"])
                return cls._response(snapshot, cached=True, stale=True)
            return {
                "available": False,
                "provider": "Open-Meteo",
                "location": cls.LOCATION,
                "cached": False,
                "stale": False,
                "message": "Match-day weather is temporarily unavailable.",
            }

        ttl_seconds = max(60, int(getattr(settings, "EXTERNAL_WEATHER_CACHE_SECONDS", 1800)))
        snapshot, _ = ExternalApiSnapshot.objects.update_or_create(
            provider=cls.PROVIDER,
            cache_key=cls.CACHE_KEY,
            defaults={
                "payload": payload,
                "expires_at": now + timedelta(seconds=ttl_seconds),
                "last_error": "",
            },
        )
        return cls._response(snapshot, cached=False, stale=False)

    @classmethod
    def _fetch(cls):
        params = {
            "latitude": "-33.8688",
            "longitude": "151.2093",
            "current": ",".join(cls.CURRENT_FIELDS),
            "timezone": "Australia/Sydney",
            "forecast_days": "1",
        }
        request = Request(
            f"{cls.ENDPOINT}?{urlencode(params)}",
            headers={
                "Accept": "application/json",
                "User-Agent": "TeamFlow/2.0 match-day-weather",
            },
        )
        timeout = float(getattr(settings, "EXTERNAL_API_TIMEOUT_SECONDS", 3.0))

        try:
            with urlopen(request, timeout=timeout) as response:
                status_code = getattr(response, "status", 200)
                if status_code != 200:
                    raise ExternalWeatherError("Unexpected provider response.")
                raw = response.read(cls.MAX_RESPONSE_BYTES + 1)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            raise ExternalWeatherError("Weather provider request failed.") from exc

        if len(raw) > cls.MAX_RESPONSE_BYTES:
            raise ExternalWeatherError("Weather provider response was too large.")

        try:
            document = json.loads(raw.decode("utf-8"))
            current = document["current"]
            units = document.get("current_units", {})
            values = {field: current[field] for field in cls.CURRENT_FIELDS}
            values["time"] = current["time"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise ExternalWeatherError("Weather provider returned malformed data.") from exc

        numeric_fields = (
            "temperature_2m",
            "apparent_temperature",
            "precipitation",
            "weather_code",
            "wind_speed_10m",
            "is_day",
        )
        if any(not isinstance(values[field], (int, float)) for field in numeric_fields):
            raise ExternalWeatherError("Weather provider returned invalid values.")
        if not isinstance(values["time"], str):
            raise ExternalWeatherError("Weather provider returned an invalid timestamp.")

        return {
            "current": values,
            "units": {
                "temperature_2m": units.get("temperature_2m", "°C"),
                "apparent_temperature": units.get("apparent_temperature", "°C"),
                "precipitation": units.get("precipitation", "mm"),
                "wind_speed_10m": units.get("wind_speed_10m", "km/h"),
            },
        }

    @classmethod
    def _response(cls, snapshot, *, cached, stale):
        return {
            "available": True,
            "provider": "Open-Meteo",
            "location": cls.LOCATION,
            "cached": cached,
            "stale": stale,
            "fetched_at": snapshot.updated_at,
            "expires_at": snapshot.expires_at,
            "current": snapshot.payload["current"],
            "units": snapshot.payload.get("units", {}),
            "attribution": {
                "label": "Weather data by Open-Meteo",
                "url": "https://open-meteo.com/",
            },
        }
