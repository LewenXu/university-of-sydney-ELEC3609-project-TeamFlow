"""Real SQLite contention checks in an isolated, migrated file database.

The subprocess prevents Django's default shared-memory test database from
producing SQLITE_LOCKED artifacts and never opens the application database.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def _file_database_probe(database_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    import time

    os.environ["TEAMFLOW_DB_PATH"] = database_path
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import django
    django.setup()

    from django.conf import settings
    from django.core.exceptions import ValidationError
    from django.core.management import call_command
    from django.db import close_old_connections, connection, connections
    from rest_framework.response import Response
    from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
    from rest_framework_simplejwt.tokens import AccessToken

    from core.authentication import SessionJWTAuthentication
    from core.auth_utils import revoke_token_session, rotate_session_tokens, set_auth_cookies
    from core.models import ActiveSlot, CustomUser, ManagerProfile, Player, Team
    from core.services import LeagueService

    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    call_command("migrate", interactive=False, verbosity=0)
    assert str(connection.settings_dict["NAME"]) == database_path
    assert connection.settings_dict["OPTIONS"]["transaction_mode"] == "IMMEDIATE"

    def race(*actions):
        gate = Barrier(len(actions))
        connection_ids = []

        def worker(action):
            close_old_connections()
            connection.ensure_connection()
            connection_ids.append(id(connection.connection))
            gate.wait(timeout=10)

            def contend(execute, sql, params, many, context):
                result = execute(sql, params, many, context)
                # Hold the real service transaction's write reservation long
                # enough for the competing connection to attempt its BEGIN.
                if sql.upper().startswith("BEGIN"):
                    time.sleep(0.05)
                return result

            try:
                with connection.execute_wrapper(contend):
                    value = action()
                return {"outcome": "success", "value": value}
            except (ValidationError, TokenError, InvalidToken) as exc:
                return {"outcome": "rejected", "reason": str(exc)}
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            results = list(pool.map(worker, actions))
        assert len(set(connection_ids)) == len(actions), "Workers must use distinct SQLite connections."
        return results

    def manager(number):
        user = CustomUser.objects.create_user(
            username=f"concurrent-manager-{number}", email=f"manager{number}@example.com",
            password="Concurrent-secret-2026!", role=CustomUser.Role.MANAGER,
        )
        return ManagerProfile.objects.create(user=user, legacy_manager_id=880000 + number)

    def team(number):
        return Team.objects.create(local_name="Concurrency", team_name=f"Team {number}", slug=f"concurrent-{number}")

    report = {}
    first, second = manager(1), manager(2)
    target = team(1)
    results = race(
        lambda: LeagueService.assign_manager_to_team(first, target).pk,
        lambda: LeagueService.assign_manager_to_team(second, target).pk,
    )
    assert sorted(row["outcome"] for row in results) == ["rejected", "success"], results
    assert ManagerProfile.objects.filter(team=target).count() == 1
    assert ManagerProfile.objects.filter(pk__in=[first.pk, second.pk], team__isnull=True, appointed_at__isnull=True).count() == 1
    report["two_managers_one_team"] = {"outcomes": [row["outcome"] for row in results], "owners": 1, "connections": 2}

    single = manager(3)
    left, right = team(2), team(3)
    results = race(
        lambda: LeagueService.assign_manager_to_team(single, left).team_id,
        lambda: LeagueService.assign_manager_to_team(single, right).team_id,
    )
    assert sorted(row["outcome"] for row in results) == ["rejected", "success"], results
    single.refresh_from_db()
    assert single.team_id in [left.pk, right.pk] and single.appointed_at is not None
    assert ManagerProfile.objects.filter(team_id__in=[left.pk, right.pk]).count() == 1
    report["one_manager_two_teams"] = {"outcomes": [row["outcome"] for row in results], "appointments": 1, "connections": 2}

    players = [
        Player.objects.create(first_name=f"Player {number}", last_name="Concurrent", position_id=1, team_id=single.team_id)
        for number in (1, 2)
    ]
    results = race(
        lambda: LeagueService.assign_active_slot(single, players[0].pk, 1).pk,
        lambda: LeagueService.assign_active_slot(single, players[1].pk, 1).pk,
    )
    assert sorted(row["outcome"] for row in results) == ["rejected", "success"], results
    assert ActiveSlot.objects.filter(team_id=single.team_id, slot_number=1).count() == 1
    assert Player.objects.filter(pk__in=[player.pk for player in players], active_slot__isnull=True).count() == 1
    report["two_players_one_slot"] = {"outcomes": [row["outcome"] for row in results], "slots": 1, "waitlist": 1, "connections": 2}

    supporter = CustomUser.objects.create_user(username="concurrent-supporter", email="concurrent@example.com", password="Concurrent-secret-2026!")
    response = Response()
    refresh = set_auth_cookies(response, supporter)
    raw_refresh, raw_access = str(refresh), str(refresh.access_token)
    results = race(lambda: rotate_session_tokens(raw_refresh), lambda: revoke_token_session(AccessToken(raw_access)).pk)
    assert results[1]["outcome"] == "success", results
    assert results[0]["outcome"] in {"success", "rejected"}, results
    try:
        SessionJWTAuthentication().get_user(AccessToken(raw_access))
    except InvalidToken:
        pass
    else:
        raise AssertionError("Logout must revoke the previous access token.")
    if results[0]["outcome"] == "success":
        rotated_access, rotated_refresh = results[0]["value"]
        try:
            SessionJWTAuthentication().get_user(AccessToken(rotated_access))
        except InvalidToken:
            pass
        else:
            raise AssertionError("Logout must revoke access created by the racing refresh.")
        try:
            rotate_session_tokens(rotated_refresh)
        except TokenError:
            pass
        else:
            raise AssertionError("Logout must revoke refresh created by the racing refresh.")
    report["refresh_and_logout"] = {"outcomes": [row["outcome"] for row in results], "session_revoked": True, "connections": 2}

    refresh = set_auth_cookies(Response(), supporter)
    raw_refresh = str(refresh)
    results = race(lambda: rotate_session_tokens(raw_refresh), lambda: rotate_session_tokens(raw_refresh))
    assert sorted(row["outcome"] for row in results) == ["rejected", "success"], results
    winner = next(row for row in results if row["outcome"] == "success")
    SessionJWTAuthentication().get_user(AccessToken(winner["value"][0]))
    report["same_refresh_replay"] = {"outcomes": [row["outcome"] for row in results], "valid_successor": True, "connections": 2}
    connections.close_all()
    return report


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--probe":
    print(json.dumps(_file_database_probe(sys.argv[2]), sort_keys=True))
    raise SystemExit(0)


from django.test import SimpleTestCase


class FileBackedConcurrencyTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with tempfile.TemporaryDirectory(prefix="teamflow-concurrency-") as directory:
            environment = os.environ.copy()
            environment["TEAMFLOW_CACHE_DIR"] = str(Path(directory) / "cache")
            completed = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--probe", str(Path(directory) / "isolated.sqlite3")],
                capture_output=True, text=True, env=environment, timeout=60,
            )
            if completed.returncode:
                raise AssertionError(f"File-backed concurrency probe failed:\n{completed.stderr}\n{completed.stdout}")
            cls.report = json.loads(completed.stdout.strip().splitlines()[-1])

    def assert_one_winner(self, key):
        self.assertCountEqual(self.report[key]["outcomes"], ["success", "rejected"])
        self.assertEqual(self.report[key]["connections"], 2)

    def test_two_managers_cannot_claim_same_team(self):
        self.assert_one_winner("two_managers_one_team")
        self.assertEqual(self.report["two_managers_one_team"]["owners"], 1)

    def test_manager_cannot_concurrently_claim_two_teams(self):
        self.assert_one_winner("one_manager_two_teams")
        self.assertEqual(self.report["one_manager_two_teams"]["appointments"], 1)

    def test_competing_players_cannot_overwrite_occupied_slot(self):
        self.assert_one_winner("two_players_one_slot")
        self.assertEqual(self.report["two_players_one_slot"]["waitlist"], 1)

    def test_logout_revokes_any_tokens_created_by_racing_refresh(self):
        self.assertTrue(self.report["refresh_and_logout"]["session_revoked"])
        self.assertEqual(self.report["refresh_and_logout"]["connections"], 2)

    def test_refresh_replay_has_only_one_valid_successor(self):
        self.assert_one_winner("same_refresh_replay")
        self.assertTrue(self.report["same_refresh_replay"]["valid_successor"])
