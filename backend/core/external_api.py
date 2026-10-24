import json
import math
import ssl
import uuid
from datetime import datetime, timedelta
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import certifi
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import ExternalApiRefreshLease, ExternalApiSnapshot


class ExternalWeatherError(Exception):
    """A safe boundary error for the optional weather provider."""


class MatchdayWeatherService:
    PROVIDER = "open-meteo"
    CACHE_KEY = "sydney-matchday-current"
    LOCATION = "Sydney, NSW"
    ENDPOINT = "https://api.open-meteo.com/v1/forecast"
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

    MAX_RESPONSE_BYTES = 64 * 1024
    REFRESH_LEASE_SECONDS = 30
    FAILURE_RETRY_SECONDS = 5

    CURRENT_FIELDS = (
        "temperature_2m",
        "apparent_temperature",
        "precipitation",
        "weather_code",
        "wind_speed_10m",
        "is_day",
    )

    DEFAULT_UNITS = {
        "temperature_2m": "°C",
        "apparent_temperature": "°C",
        "precipitation": "mm",
        "wind_speed_10m": "km/h",
    }

    WEATHER_CODES = frozenset({
        0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57,
        61, 63, 65, 66, 67, 71, 73, 75, 77,
        80, 81, 82, 85, 86, 95, 96, 97, 99,
    })

    @classmethod
    def _snapshot(cls):
        snapshot = ExternalApiSnapshot.objects.filter(
            provider=cls.PROVIDER,
            cache_key=cls.CACHE_KEY,
        ).first()

        if snapshot is None or not isinstance(snapshot.payload, dict):
            return None

        # Persisted JSON may come from an older version or a damaged import.
        # Apply the provider boundary before trusting it as a safe fallback.
        try:
            snapshot.payload = cls._validate_document({
                "current": snapshot.payload.get("current"),
                "current_units": snapshot.payload.get("units", {}),
            })
        except ExternalWeatherError:
            return None

        return snapshot

    @classmethod
    def _fallback(cls, *, cached=True):
        snapshot = cls._snapshot()

        if snapshot and snapshot.payload:
            return cls._response(
                snapshot,
                cached=cached,
                stale=snapshot.expires_at <= timezone.now(),
            )

        return {
            "available": False,
            "provider": "Open-Meteo",
            "location": cls.LOCATION,
            "cached": False,
            "stale": False,
            "message": "Match-day weather is temporarily unavailable.",
        }

    @classmethod
    def _acquire_refresh(cls):
        lease, _ = ExternalApiRefreshLease.objects.get_or_create(
            provider=cls.PROVIDER,
            cache_key=cls.CACHE_KEY,
        )

        now = timezone.now()
        token = uuid.uuid4().hex

        claimed = ExternalApiRefreshLease.objects.filter(
            pk=lease.pk,
            expires_at__lte=now,
        ).update(
            owner=token,
            expires_at=now + timedelta(
                seconds=cls.REFRESH_LEASE_SECONDS,
            ),
        )

        return token if claimed else None

    @classmethod
    def _publish(cls, token, payload):
        # This conditional write holds the lease row's write lock until
        # the short transaction commits. Provider I/O happens outside it.
        with transaction.atomic():
            now = timezone.now()

            owned = ExternalApiRefreshLease.objects.filter(
                provider=cls.PROVIDER,
                cache_key=cls.CACHE_KEY,
                owner=token,
                expires_at__gt=now,
            ).update(owner=token)

            if not owned:
                return False

            if payload is None:
                ExternalApiSnapshot.objects.filter(
                    provider=cls.PROVIDER,
                    cache_key=cls.CACHE_KEY,
                ).update(
                    last_error=(
                        "The provider was unavailable during "
                        "the latest refresh."
                    ),
                )
            else:
                ttl_seconds = max(
                    60,
                    int(
                        getattr(
                            settings,
                            "EXTERNAL_WEATHER_CACHE_SECONDS",
                            1800,
                        )
                    ),
                )

                ExternalApiSnapshot.objects.update_or_create(
                    provider=cls.PROVIDER,
                    cache_key=cls.CACHE_KEY,
                    defaults={
                        "payload": payload,
                        "expires_at": now + timedelta(
                            seconds=ttl_seconds,
                        ),
                        "last_error": "",
                    },
                )

            return True

    @classmethod
    def _release_refresh(cls, token, *, failed=False):
        delay = cls.FAILURE_RETRY_SECONDS if failed else 0

        ExternalApiRefreshLease.objects.filter(
            provider=cls.PROVIDER,
            cache_key=cls.CACHE_KEY,
            owner=token,
        ).update(
            owner="",
            expires_at=timezone.now() + timedelta(seconds=delay),
        )

    @classmethod
    def get_conditions(cls):
        snapshot = cls._snapshot()

        if (
            snapshot
            and snapshot.payload
            and snapshot.expires_at > timezone.now()
        ):
            return cls._response(snapshot, cached=True, stale=False)

        token = cls._acquire_refresh()

        if token is None:
            return cls._fallback()

        failed = False

        try:
            # Another worker may have populated the cache between
            # our initial read and successful lease acquisition.
            snapshot = cls._snapshot()

            if (
                snapshot
                and snapshot.payload
                and snapshot.expires_at > timezone.now()
            ):
                return cls._response(snapshot, cached=True, stale=False)

            try:
                payload = cls._fetch()
            except ExternalWeatherError:
                failed = True
                cls._publish(token, None)
                return cls._fallback()

            published = cls._publish(token, payload)
            return cls._fallback(cached=not published)

        finally:
            cls._release_refresh(token, failed=failed)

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

        timeout = float(
            getattr(settings, "EXTERNAL_API_TIMEOUT_SECONDS", 3.0)
        )

        try:
            with urlopen(
                request,
                timeout=timeout,
                context=cls.SSL_CONTEXT,
            ) as response:
                if getattr(response, "status", 200) != 200:
                    raise ExternalWeatherError(
                        "Unexpected provider response."
                    )

                raw = response.read(cls.MAX_RESPONSE_BYTES + 1)

        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            HTTPException,
        ) as exc:
            raise ExternalWeatherError(
                "Weather provider request failed."
            ) from exc

        if len(raw) > cls.MAX_RESPONSE_BYTES:
            raise ExternalWeatherError(
                "Weather provider response was too large."
            )

        try:
            document = json.loads(raw.decode("utf-8"))
        except (
            UnicodeDecodeError,
            ValueError,
            RecursionError,
        ) as exc:
            raise ExternalWeatherError(
                "Weather provider returned malformed JSON."
            ) from exc

        return cls._validate_document(document)

    @classmethod
    def _validate_document(cls, document):
        if not isinstance(document, dict):
            raise ExternalWeatherError(
                "Weather provider returned an invalid document."
            )

        current = document.get("current")
        units = document.get("current_units", {})

        if not isinstance(current, dict) or not isinstance(units, dict):
            raise ExternalWeatherError(
                "Weather provider returned malformed data."
            )

        values = {}

        for field in cls.CURRENT_FIELDS:
            value = current.get(field)

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ExternalWeatherError(
                    "Weather provider returned invalid values."
                )

            try:
                finite = math.isfinite(value)
            except OverflowError as exc:
                raise ExternalWeatherError(
                    "Weather provider returned oversized values."
                ) from exc

            if not finite:
                raise ExternalWeatherError(
                    "Weather provider returned non-finite values."
                )

            values[field] = value

        if values["precipitation"] < 0 or values["wind_speed_10m"] < 0:
            raise ExternalWeatherError(
                "Weather provider returned negative measurements."
            )

        if (
            type(values["weather_code"]) is not int
            or values["weather_code"] not in cls.WEATHER_CODES
        ):
            raise ExternalWeatherError(
                "Weather provider returned an invalid weather code."
            )

        if (
            type(values["is_day"]) is not int
            or values["is_day"] not in (0, 1)
        ):
            raise ExternalWeatherError(
                "Weather provider returned an invalid day indicator."
            )

        timestamp = current.get("time")

        if (
            not isinstance(timestamp, str)
            or not 1 <= len(timestamp) <= 64
            or "T" not in timestamp
        ):
            raise ExternalWeatherError(
                "Weather provider returned an invalid timestamp."
            )

        try:
            datetime.fromisoformat(timestamp)
        except ValueError as exc:
            raise ExternalWeatherError(
                "Weather provider returned an invalid timestamp."
            ) from exc

        values["time"] = timestamp

        validated_units = {}

        for field, default in cls.DEFAULT_UNITS.items():
            unit = units.get(field, default)

            if (
                not isinstance(unit, str)
                or not unit.strip()
                or len(unit) > 32
            ):
                raise ExternalWeatherError(
                    "Weather provider returned invalid units."
                )

            validated_units[field] = unit.strip()

        return {
            "current": values,
            "units": validated_units,
        }

    @classmethod
    def _response(cls, snapshot, *, cached, stale):
        observed_at = datetime.fromisoformat(snapshot.payload["current"]["time"])
        if observed_at.tzinfo is None:
            # The provider request explicitly selects Australia/Sydney.
            observed_at = observed_at.replace(tzinfo=ZoneInfo("Australia/Sydney"))

        return {
            "available": True,
            "provider": "Open-Meteo",
            "location": cls.LOCATION,
            "cached": cached,
            "stale": stale,
            "observed_at": observed_at.isoformat(),
            "fetched_at": snapshot.updated_at,
            "expires_at": snapshot.expires_at,
            "current": snapshot.payload["current"],
            "units": snapshot.payload.get("units", {}),
            "attribution": {
                "label": "Weather data by Open-Meteo",
                "url": "https://open-meteo.com/",
            },
        }
