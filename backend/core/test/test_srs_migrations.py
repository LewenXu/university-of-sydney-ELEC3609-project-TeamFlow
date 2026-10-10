"""Exercise real historical SQLite schemas in disposable subprocess databases.

These tests never migrate the application's database or the test runner's DB.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from django.test import SimpleTestCase


MIGRATION_PROBE = r'''
import json
import django
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

old_target = [("core", "0002_external_weather_snapshot")]
new_target = [("core", "0003_srs_reference_schema")]
executor = MigrationExecutor(connection)
executor.migrate(old_target)
old_apps = executor.loader.project_state(old_target).apps
User = old_apps.get_model("core", "CustomUser")
Team = old_apps.get_model("core", "Team")
Player = old_apps.get_model("core", "Player")
Manager = old_apps.get_model("core", "ManagerProfile")
Favourite = old_apps.get_model("core", "Favourite")
Slot = old_apps.get_model("core", "ActiveSlot")
for pk in range(1, 9):
    User.objects.create(pk=pk, username=f"legacy{pk}", email=f"legacy{pk}@example.com", role="MANAGER" if pk <= 5 else ("ADMIN" if pk == 8 else "USER"))
for pk in range(1, 8):
    Team.objects.create(pk=pk, local_name=f"Local{pk}", team_name=f"Team{pk}", slug=f"team-{pk}", status="ACTIVE", founded_year=1900 + pk)
positions = ["Fullback", "Wing", "Centre", "Halfback", "Forward"]
states = ["ACTIVE", "INJURED", "SUSPENDED", "RELEASED"]
for pk in range(1, 55):
    Player.objects.create(pk=pk, first_name=f"First{pk}", last_name=f"Last{pk}", position=positions[(pk - 1) % 5], status="ACTIVE" if pk <= 35 else states[(pk - 1) % 4], jersey_number=pk, team_id=(pk - 1) // 5 + 1 if pk <= 35 else (1 if pk % 2 else None))
for pk, team_id in enumerate([1, 2, 4, 7, None], 1):
    Manager.objects.create(pk=pk, user_id=pk, legacy_manager_id=100 + pk, team_id=team_id)
for pk in range(1, 36):
    Slot.objects.create(pk=pk, team_id=(pk - 1) // 5 + 1, player_id=pk, slot_number=(pk - 1) % 5 + 1)
Favourite.objects.create(pk=1, user_id=6, team_id=1)
Favourite.objects.create(pk=2, user_id=7, team_id=7)

def raw_snapshot():
    snapshot = {}
    with connection.cursor() as cursor:
        for table in ["customuser", "team", "player", "managerprofile", "favourite", "activeslot"]:
            cursor.execute(f"SELECT * FROM core_{table} ORDER BY id")
            snapshot[table] = cursor.fetchall()
    return snapshot

scenario = SCENARIO
if scenario == "refuse_invalid_year":
    Team.objects.filter(pk=7).update(founded_year=1799)
    before = raw_snapshot()
    try:
        MigrationExecutor(connection).migrate(new_target)
    except ValueError as exc:
        assert "invalid founded year" in str(exc), str(exc)
    else:
        raise AssertionError("Invalid legacy data was silently accepted")
    assert before == raw_snapshot(), "A failed migration changed legacy records"
    assert not MigrationExecutor(connection).loader.applied_migrations.get(("core", "0003_srs_reference_schema")), "Failed migration was marked applied"
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA table_info(core_player)")
        columns = {row[1] for row in cursor.fetchall()}
    assert "position" in columns and "position_id" not in columns and "joined_at" in columns, columns
    assert "core_positiontype" not in connection.introspection.table_names()
    print(json.dumps({"scenario": scenario, "refused": True, "unchanged": True}))
else:
    expected_players = list(Player.objects.order_by("pk").values("id", "first_name", "last_name", "position", "status", "team_id", "jersey_number", "joined_at"))
    expected_slots = list(Slot.objects.order_by("pk").values_list("id", "team_id", "player_id", "slot_number"))
    expected_favourites = list(Favourite.objects.order_by("pk").values_list("id", "user_id", "team_id"))
    expected_users = list(User.objects.order_by("pk").values_list("id", "username", "email", "role"))
    # Invalid appointments and derived slots must be repaired without deleting
    # the underlying accounts, players, teams, or favourite relationships.
    if scenario == "repair_derived_state":
        Team.objects.filter(pk=7).update(status="ARCHIVED")
        Player.objects.filter(pk=1).update(status="INJURED")
        expected_slots = [row for row in expected_slots if row[2] != 1]
    MigrationExecutor(connection).migrate(new_target)
    apps = MigrationExecutor(connection).loader.project_state(new_target).apps
    User = apps.get_model("core", "CustomUser")
    Team = apps.get_model("core", "Team")
    Player = apps.get_model("core", "Player")
    Manager = apps.get_model("core", "ManagerProfile")
    Favourite = apps.get_model("core", "Favourite")
    Slot = apps.get_model("core", "ActiveSlot")
    Position = apps.get_model("core", "PositionType")
    Status = apps.get_model("core", "PlayerStatus")
    assert list(Position.objects.values_list("id", "label")) == list(enumerate(positions, 1))
    assert list(Status.objects.values_list("id", "label")) == list(enumerate(["Active", "Injured", "Suspended", "Released"], 1))
    role_map = {"USER": 1, "MANAGER": 2, "ADMIN": 3}
    assert list(User.objects.order_by("pk").values_list("id", "username", "email", "role")) == [(pk, username, email, role_map[role]) for pk, username, email, role in expected_users]
    for expected in expected_players:
        player = Player.objects.get(pk=expected["id"])
        assert player.first_name == expected["first_name"] and player.last_name == expected["last_name"]
        assert player.position_id == positions.index(expected["position"]) + 1
        expected_status = "INJURED" if scenario == "repair_derived_state" and player.pk == 1 else expected["status"]
        assert player.status_id == states.index(expected_status) + 1
        assert player.team_id == expected["team_id"] and player.jersey_number == expected["jersey_number"]
        assert player.created_at == expected["joined_at"]
    assert list(Slot.objects.order_by("pk").values_list("id", "team_id", "player_id", "slot_number")) == expected_slots
    assert list(Favourite.objects.order_by("pk").values_list("id", "user_id", "team_id")) == expected_favourites
    for manager in Manager.objects.order_by("pk"):
        if scenario == "repair_derived_state" and manager.pk == 4:
            assert manager.team_id is None
        assert (manager.team_id is None) == (manager.appointed_at is None)
    counts = {model._meta.model_name: model.objects.count() for model in (User, Team, Player, Manager, Favourite, Slot)}
    assert counts == {"customuser": 8, "team": 7, "player": 54, "managerprofile": 5, "favourite": 2, "activeslot": len(expected_slots)}, counts
    if scenario == "flush":
        from django.core.management import call_command
        call_command("flush", interactive=False, verbosity=0)
        assert Position.objects.count() == 5 and Status.objects.count() == 4
        assert User.objects.count() == 0 and Player.objects.count() == 0
        Player.objects.create(first_name="After", last_name="Flush", position_id=2, status_id=1)
        assert Player.objects.count() == 1
    if scenario == "round_trip":
        MigrationExecutor(connection).migrate(old_target)
        apps = MigrationExecutor(connection).loader.project_state(old_target).apps
        OldUser = apps.get_model("core", "CustomUser")
        OldPlayer = apps.get_model("core", "Player")
        assert list(OldUser.objects.order_by("pk").values_list("id", "username", "email", "role")) == expected_users
        assert list(OldPlayer.objects.order_by("pk").values("id", "first_name", "last_name", "position", "status", "team_id", "jersey_number", "joined_at")) == expected_players
        MigrationExecutor(connection).migrate(new_target)
        assert apps.get_model("core", "Team").objects.count() == 7
    print(json.dumps({"scenario": scenario, "counts": counts, "references": [Position.objects.count(), Status.objects.count()], "identities_preserved": True}))
connection.close()
'''


class SrsMigrationTests(SimpleTestCase):
    def run_probe(self, scenario):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix="teamflow-migration-test-") as temporary:
            env = os.environ.copy()
            env.update({
                "DJANGO_SETTINGS_MODULE": "backend.settings",
                "TEAMFLOW_DB_PATH": str(Path(temporary) / "isolated.sqlite3"),
                "TEAMFLOW_CACHE_DIR": str(Path(temporary) / "cache"),
                "PYTHONIOENCODING": "utf-8",
            })
            script = MIGRATION_PROBE.replace("scenario = SCENARIO", f"scenario = {scenario!r}")
            result = subprocess.run([sys.executable, "-c", script], cwd=project, env=env, text=True, capture_output=True, encoding="utf-8", timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(result.stdout.strip().splitlines()[-1])

    def test_upgrade_preserves_all_legacy_identities_and_reference_meanings(self):
        result = self.run_probe("upgrade")
        self.assertTrue(result["identities_preserved"])
        self.assertEqual(result["references"], [5, 4])

    def test_invalid_legacy_year_refuses_upgrade_atomically(self):
        result = self.run_probe("refuse_invalid_year")
        self.assertTrue(result["refused"])
        self.assertTrue(result["unchanged"])

    def test_upgrade_repairs_only_invalid_derived_relationships(self):
        result = self.run_probe("repair_derived_state")
        self.assertEqual(result["counts"]["player"], 54)
        self.assertEqual(result["counts"]["activeslot"], 34)

    def test_reverse_and_reapply_preserve_string_and_foreign_key_meanings(self):
        self.assertTrue(self.run_probe("round_trip")["identities_preserved"])

    def test_flush_reseeds_fixed_references_without_demo_accounts(self):
        self.assertEqual(self.run_probe("flush")["references"], [5, 4])
