"""Subprocess helper for weather cache concurrency tests."""

import json
import os
from pathlib import Path
import sys
import time
import uuid
from unittest.mock import patch


def main():
    backend_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(backend_dir))

    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE",
        "backend.settings",
    )

    import django

    django.setup()

    from datetime import timedelta

    from django.db import connection
    from django.utils import timezone

    from core.external_api import MatchdayWeatherService
    from core.models import ExternalApiSnapshot
    from core.test.test_external_api import (
        FakeResponse,
        VALID_PROVIDER_PAYLOAD,
    )

    directory = Path(sys.argv[1])
    mode = sys.argv[2]
    cache_key = sys.argv[3]

    MatchdayWeatherService.CACHE_KEY = cache_key

    if mode == "seed":
        ExternalApiSnapshot.objects.create(
            provider=MatchdayWeatherService.PROVIDER,
            cache_key=cache_key,
            payload={
                "current": VALID_PROVIDER_PAYLOAD["current"],
                "units": VALID_PROVIDER_PAYLOAD["current_units"],
            },
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        print("seeded")
        return

    def provider_response(*_args, **_kwargs):
        if connection.in_atomic_block:
            raise RuntimeError(
                "Provider request must run outside a database transaction."
            )

        calls_dir = directory / "calls"
        calls_dir.mkdir(exist_ok=True)
        (calls_dir / uuid.uuid4().hex).touch()

        if mode == "hold":
            (directory / "started").touch()
            deadline = time.monotonic() + 20

            while not (directory / "release").exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError("Test worker release timed out.")

                time.sleep(0.02)

        return FakeResponse(VALID_PROVIDER_PAYLOAD)

    with patch(
        "core.external_api.urlopen",
        side_effect=provider_response,
    ):
        result = MatchdayWeatherService.get_conditions()

    print(json.dumps(result, default=str))


if __name__ == "__main__":
    main()