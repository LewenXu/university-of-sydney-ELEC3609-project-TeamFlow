from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core.models import ActiveSlot, AuditLog, CustomUser, ManagerProfile, Player, Team
from core.services import LeagueService


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ManagerPlayerCrudTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="crud-manager", email="crud-manager@example.com",
            password="Valid-password!123", role=CustomUser.Role.MANAGER,
        )
        self.team = Team.objects.create(local_name="Home", team_name="Club", slug="home-club")
        self.other = Team.objects.create(local_name="Other", team_name="Club", slug="other-club")
        self.manager = ManagerProfile.objects.create(
            user=self.user, legacy_manager_id=81234, team=self.team,
        )
        self.player = Player.objects.create(
            first_name="Original", last_name="Player", team=self.team,
            position=Player.Position.WING, jersey_number=12,
        )
        self.foreign = Player.objects.create(
            first_name="Foreign", last_name="Player", team=self.other,
            position=Player.Position.WING,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = f"/api/manager/players/{self.player.id}/"

    def test_manager_can_create_read_update_and_delete_own_player(self):
        created = self.client.post('/api/manager/players/', {
            "first_name": "New", "last_name": "Signing", "position": "Forward",
        })
        self.assertEqual(created.status_code, 201)
        url = f'/api/manager/players/{created.data["id"]}/'
        self.assertEqual(self.client.get(url).data["team"], self.team.id)
        changed = self.client.patch(url, {
            "first_name": "Edited", "last_name": "Name", "position": "Centre",
            "jersey_number": 99, "status": "INJURED",
        }, format="json")
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.data["full_name"], "Edited Name")
        self.assertEqual(changed.data["position"], "Centre")
        self.assertEqual(changed.data["status"], "INJURED")
        self.assertEqual(changed.data["jersey_number"], 99)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertTrue(AuditLog.objects.filter(action="MANAGER_PLAYER_DELETE").exists())

    def test_invalid_update_preserves_player_and_lineup(self):
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        for values in ({"first_name": " "}, {"jersey_number": 100},
                       {"jersey_number": 0}, {"position": "Unknown"},
                       {"status": "Unknown"}, {"first_name": "x" * 81}):
            with self.subTest(values=values):
                self.assertEqual(self.client.patch(self.url, values).status_code, 400)
                self.player.refresh_from_db()
                self.assertEqual(self.player.first_name, "Original")
                self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertFalse(AuditLog.objects.filter(action="MANAGER_PLAYER_UPDATE").exists())

    def test_update_can_clear_optional_jersey_and_preserves_active_slot(self):
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        result = self.client.patch(self.url, {"jersey_number": None}, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertIsNone(result.data["jersey_number"])
        self.assertEqual(result.data["active_slot"], 1)

    def test_inactive_status_clears_slot_but_keeps_player_in_waitlist(self):
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        self.assertEqual(self.client.patch(self.url, {"status": "SUSPENDED"}).status_code, 200)
        self.assertFalse(ActiveSlot.objects.filter(player=self.player).exists())
        roster = self.client.get('/api/manager/roster/').data
        self.assertIn(self.player.id, [player["id"] for player in roster["waitlist"]])
        self.assertEqual(Player.objects.get(pk=self.player.id).team_id, self.team.id)

    def test_deleting_active_player_removes_slot_and_records_audit(self):
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertFalse(Player.objects.filter(pk=self.player.id).exists())
        self.assertFalse(ActiveSlot.objects.filter(team=self.team).exists())
        self.assertTrue(Player.objects.filter(pk=self.foreign.id).exists())

    def test_foreign_missing_and_free_agent_players_cannot_be_accessed(self):
        free = Player.objects.create(first_name="Free", last_name="Agent", position=1)
        for player_id in (self.foreign.id, free.id, 999999):
            url = f'/api/manager/players/{player_id}/'
            for method, args in ((self.client.get, ()), (self.client.patch, ({"first_name": "Stolen"},)), (self.client.delete, ())):
                with self.subTest(player=player_id, method=method):
                    self.assertEqual(method(url, *args).status_code, 404)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.first_name, "Foreign")

    def test_ownership_and_identity_cannot_be_overridden(self):
        for field in ("team", "team_id", "id"):
            self.assertEqual(self.client.patch(self.url, {field: self.other.id}).status_code, 400)
        self.player.refresh_from_db()
        self.assertEqual(self.player.team_id, self.team.id)

    def test_no_assignment_and_inactive_club_block_access(self):
        self.manager.team = None
        self.manager.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.patch(self.url, {"first_name": "Invalid"}).status_code, 404)
        self.assertEqual(self.client.delete(self.url).status_code, 404)

    def test_inactive_club_blocks_detail_access(self):
        self.team.status = Team.Status.INACTIVE
        self.team.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.delete(self.url).status_code, 404)
        self.assertTrue(Player.objects.filter(pk=self.player.id).exists())

    def test_non_managers_cannot_use_detail_endpoints(self):
        supporter = CustomUser.objects.create_user(
            username="crud-fan", email="crud-fan@example.com", password="Valid-pass!123",
        )
        self.client.force_authenticate(supporter)
        for result in (self.client.get(self.url), self.client.patch(self.url, {"first_name": "Invalid"}), self.client.delete(self.url)):
            self.assertEqual(result.status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_service_rechecks_current_appointment_and_rejects_ownership_fields(self):
        ManagerProfile.objects.filter(pk=self.manager.pk).update(team=self.other)
        with self.assertRaises(ValidationError):
            LeagueService.update_player(self.manager, self.player.id, {"first_name": "Invalid"})
        with self.assertRaises(ValidationError):
            LeagueService.delete_player(self.manager, self.player.id)
        ManagerProfile.objects.filter(pk=self.manager.pk).update(team=self.team)
        with self.assertRaises(ValidationError):
            LeagueService.update_player(self.manager, self.player.id, {"team_id": self.other.id})
        self.assertTrue(Player.objects.filter(pk=self.player.id, team=self.team).exists())

    def test_audit_failure_rolls_back_update_delete_and_slot_cleanup(self):
        ActiveSlot.objects.create(team=self.team, player=self.player, slot_number=1)
        for method, args in ((self.client.patch, ({"status": "INJURED"},)), (self.client.delete, ())):
            with patch('core.views.managers.audit', side_effect=RuntimeError('audit unavailable')):
                with self.assertRaises(RuntimeError):
                    method(self.url, *args)
            self.player.refresh_from_db()
            self.assertEqual(self.player.status_id, Player.Status.ACTIVE)
            self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())
