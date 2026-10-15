import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from core.external_api import ExternalWeatherError, MatchdayWeatherService
from core.models import ExternalApiRefreshLease, ExternalApiSnapshot
from core.test.test_external_api import VALID_PROVIDER_PAYLOAD


class WeatherLeaseTests(TestCase):
    def setUp(self):
        self.service = MatchdayWeatherService
        self.payload = {
            "current": copy.deepcopy(
                VALID_PROVIDER_PAYLOAD["current"],
            ),
            "units": copy.deepcopy(
                VALID_PROVIDER_PAYLOAD["current_units"],
            ),
        }

    def create_snapshot(self, *, fresh):
        return ExternalApiSnapshot.objects.create(
            provider=self.service.PROVIDER,
            cache_key=self.service.CACHE_KEY,
            payload=self.payload,
            expires_at=timezone.now() + timedelta(
                minutes=10 if fresh else -10,
            ),
        )

    def create_busy_lease(self):
        return ExternalApiRefreshLease.objects.create(
            provider=self.service.PROVIDER,
            cache_key=self.service.CACHE_KEY,
            owner="a" * 32,
            expires_at=timezone.now() + timedelta(minutes=1),
        )

    def test_fresh_cache_does_not_claim_or_fetch(self):
        self.create_snapshot(fresh=True)

        with patch.object(self.service, "_fetch") as fetch:
            result = self.service.get_conditions()

        self.assertTrue(result["available"])
        self.assertTrue(result["cached"])
        self.assertFalse(result["stale"])
        self.assertFalse(ExternalApiRefreshLease.objects.exists())
        fetch.assert_not_called()

    def test_busy_lease_without_cache_returns_unavailable(self):
        self.create_busy_lease()

        with patch.object(self.service, "_fetch") as fetch:
            result = self.service.get_conditions()

        self.assertFalse(result["available"])
        self.assertFalse(ExternalApiSnapshot.objects.exists())
        fetch.assert_not_called()

    def test_busy_lease_returns_stale_snapshot(self):
        snapshot = self.create_snapshot(fresh=False)
        original_expiry = snapshot.expires_at
        original_fetch_time = snapshot.updated_at
        self.create_busy_lease()

        with patch.object(self.service, "_fetch") as fetch:
            result = self.service.get_conditions()

        self.assertTrue(result["available"])
        self.assertTrue(result["cached"])
        self.assertTrue(result["stale"])
        self.assertEqual(result["current"], self.payload["current"])

        snapshot.refresh_from_db()

        self.assertEqual(snapshot.payload, self.payload)
        self.assertEqual(snapshot.expires_at, original_expiry)
        self.assertEqual(snapshot.updated_at, original_fetch_time)
        fetch.assert_not_called()

    def test_only_one_claim_succeeds_during_valid_lease(self):
        first = self.service._acquire_refresh()
        second = self.service._acquire_refresh()

        self.assertIsNotNone(first)
        self.assertIsNone(second)

        lease = ExternalApiRefreshLease.objects.get()

        self.assertEqual(lease.owner, first)
        self.assertGreater(lease.expires_at, timezone.now())

    def test_expired_lease_can_be_reclaimed(self):
        old_token = self.service._acquire_refresh()

        ExternalApiRefreshLease.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        new_token = self.service._acquire_refresh()

        self.assertIsNotNone(new_token)
        self.assertNotEqual(old_token, new_token)
        self.assertEqual(
            ExternalApiRefreshLease.objects.get().owner,
            new_token,
        )

    def test_expired_owner_cannot_publish_without_replacement(self):
        token = self.service._acquire_refresh()

        ExternalApiRefreshLease.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        published = self.service._publish(token, self.payload)

        self.assertFalse(published)
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    def test_old_owner_cannot_overwrite_or_release_new_owner(self):
        old_token = self.service._acquire_refresh()

        ExternalApiRefreshLease.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        new_token = self.service._acquire_refresh()

        self.assertTrue(
            self.service._publish(new_token, self.payload),
        )

        old_payload = copy.deepcopy(self.payload)
        old_payload["current"]["temperature_2m"] = -20

        self.assertFalse(
            self.service._publish(old_token, old_payload),
        )

        self.service._release_refresh(old_token)

        self.assertEqual(
            ExternalApiRefreshLease.objects.get().owner,
            new_token,
        )
        self.assertEqual(
            ExternalApiSnapshot.objects.get().payload,
            self.payload,
        )

    def test_old_failure_cannot_mark_new_snapshot_as_failed(self):
        old_token = self.service._acquire_refresh()

        ExternalApiRefreshLease.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        new_token = self.service._acquire_refresh()

        self.assertTrue(
            self.service._publish(new_token, self.payload),
        )
        self.assertFalse(
            self.service._publish(old_token, None),
        )
        self.assertEqual(
            ExternalApiSnapshot.objects.get().last_error,
            "",
        )

    def test_failure_cooldown_prevents_immediate_retry_storm(self):
        with patch.object(
            self.service,
            "_fetch",
            side_effect=ExternalWeatherError("offline"),
        ) as fetch:
            first = self.service.get_conditions()
            second = self.service.get_conditions()

        self.assertFalse(first["available"])
        self.assertFalse(second["available"])
        fetch.assert_called_once()

        lease = ExternalApiRefreshLease.objects.get()

        self.assertEqual(lease.owner, "")
        self.assertGreater(lease.expires_at, timezone.now())
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    def test_refresh_can_retry_after_failure_cooldown(self):
        with patch.object(
            self.service,
            "_fetch",
            side_effect=ExternalWeatherError("offline"),
        ):
            self.service.get_conditions()

        ExternalApiRefreshLease.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with patch.object(
            self.service,
            "_fetch",
            return_value=self.payload,
        ) as fetch:
            result = self.service.get_conditions()

        self.assertTrue(result["available"])
        self.assertFalse(result["cached"])
        fetch.assert_called_once()
        self.assertEqual(
            ExternalApiRefreshLease.objects.get().owner,
            "",
        )

    def test_unexpected_provider_exception_releases_lease(self):
        with patch.object(
            self.service,
            "_fetch",
            side_effect=RuntimeError("unexpected provider bug"),
        ):
            with self.assertRaises(RuntimeError):
                self.service.get_conditions()

        lease = ExternalApiRefreshLease.objects.get()

        self.assertEqual(lease.owner, "")
        self.assertLessEqual(lease.expires_at, timezone.now())
        self.assertFalse(ExternalApiSnapshot.objects.exists())

    def test_publish_exception_releases_lease(self):
        with (
            patch.object(
                self.service,
                "_fetch",
                return_value=self.payload,
            ),
            patch.object(
                self.service,
                "_publish",
                side_effect=RuntimeError("unexpected write bug"),
            ),
        ):
            with self.assertRaises(RuntimeError):
                self.service.get_conditions()

        lease = ExternalApiRefreshLease.objects.get()

        self.assertEqual(lease.owner, "")
        self.assertLessEqual(lease.expires_at, timezone.now())

    def test_cache_is_rechecked_after_acquiring_lease(self):
        acquire = self.service._acquire_refresh

        def claim_after_other_worker_finished():
            token = acquire()
            self.create_snapshot(fresh=True)
            return token

        with (
            patch.object(
                self.service,
                "_acquire_refresh",
                side_effect=claim_after_other_worker_finished,
            ),
            patch.object(self.service, "_fetch") as fetch,
        ):
            result = self.service.get_conditions()

        self.assertTrue(result["available"])
        self.assertTrue(result["cached"])
        self.assertFalse(result["stale"])
        fetch.assert_not_called()
        self.assertEqual(
            ExternalApiRefreshLease.objects.get().owner,
            "",
        )

    def test_different_cache_keys_have_independent_leases(self):
        first = self.service._acquire_refresh()

        with patch.object(
            self.service,
            "CACHE_KEY",
            "another-weather-location",
        ):
            second = self.service._acquire_refresh()

        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(
            ExternalApiRefreshLease.objects.count(),
            2,
        )


class WeatherMultiProcessTests(SimpleTestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(
            prefix="teamflow-weather-concurrency-",
        )
        self.addCleanup(self.temporary.cleanup)

        self.directory = Path(self.temporary.name)
        self.backend = Path(__file__).resolve().parents[2]
        self.worker = Path(__file__).with_name("weather_worker.py")
        self.children = []
        self.cache_key = self._testMethodName

        self.environment = os.environ.copy()
        self.environment.update({
            "DJANGO_SETTINGS_MODULE": "backend.settings",
            "TEAMFLOW_ENV": "development",
            "DJANGO_DEBUG": "True",
            "TEAMFLOW_DB_PATH": str(
                self.directory / "isolated.sqlite3",
            ),
            "TEAMFLOW_CACHE_DIR": str(
                self.directory / "cache",
            ),
        })

        self.addCleanup(self.stop_children)

        result = subprocess.run(
            [
                sys.executable,
                str(self.backend / "manage.py"),
                "migrate",
                "--noinput",
            ],
            cwd=self.backend,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(
            result.returncode,
            0,
            result.stdout + result.stderr,
        )

    def stop_children(self):
        (self.directory / "release").touch()

        for process in self.children:
            if process.poll() is None:
                process.terminate()

            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate(timeout=5)

    def start_worker(self, mode):
        process = subprocess.Popen(
            [
                sys.executable,
                str(self.worker),
                str(self.directory),
                mode,
                self.cache_key,
            ],
            cwd=self.backend,
            env=self.environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.children.append(process)
        return process

    def collect(self, process):
        stdout, stderr = process.communicate(timeout=15)

        self.assertEqual(
            process.returncode,
            0,
            stdout + stderr,
        )

        return stdout.strip()

    def wait_until_provider_started(self, process):
        deadline = time.monotonic() + 10

        while not (self.directory / "started").exists():
            if process.poll() is not None:
                self.fail(
                    "Owner exited before provider call: "
                    + self.collect(process),
                )

            if time.monotonic() >= deadline:
                self.fail("Owner did not reach the provider call.")

            time.sleep(0.02)

    def provider_call_count(self):
        return len(list((self.directory / "calls").iterdir()))

    def run_concurrent_case(self, *, stale):
        if stale:
            seed = self.start_worker("seed")
            self.assertEqual(self.collect(seed), "seeded")

        owner = self.start_worker("hold")
        self.wait_until_provider_started(owner)

        competitors = [
            self.start_worker("quick"),
            self.start_worker("quick"),
            self.start_worker("quick"),
        ]

        for competitor in competitors:
            result = json.loads(self.collect(competitor))

            if stale:
                self.assertTrue(result["available"])
                self.assertTrue(result["cached"])
                self.assertTrue(result["stale"])
            else:
                self.assertFalse(result["available"])
                self.assertFalse(result["cached"])

        self.assertEqual(self.provider_call_count(), 1)

        (self.directory / "release").touch()
        refreshed = json.loads(self.collect(owner))

        self.assertTrue(refreshed["available"])
        self.assertFalse(refreshed["cached"])
        self.assertFalse(refreshed["stale"])

        warm = json.loads(
            self.collect(self.start_worker("quick")),
        )

        self.assertTrue(warm["available"])
        self.assertTrue(warm["cached"])
        self.assertFalse(warm["stale"])
        self.assertEqual(self.provider_call_count(), 1)

    def test_cold_cache_is_refreshed_by_one_process(self):
        self.run_concurrent_case(stale=False)

    def test_expired_cache_is_refreshed_by_one_process(self):
        self.run_concurrent_case(stale=True)