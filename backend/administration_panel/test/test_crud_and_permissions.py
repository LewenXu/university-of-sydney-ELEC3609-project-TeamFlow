from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import ActiveSlot, Announcement, AuditLog, CustomUser, ManagerProfile, Player, Team


FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class AdministrationCrudAndPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Strong-admin-passphrase-2026!"
        cls.admin = CustomUser.objects.create_user(
            username="operations-admin",
            email="operations-admin@example.com",
            password=cls.password,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
            is_superuser=False,
            first_name="Operations",
            last_name="Admin",
        )
        cls.second_admin = CustomUser.objects.create_user(
            username="second-admin",
            email="second-admin@example.com",
            password=cls.password,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        cls.supporter = CustomUser.objects.create_user(
            username="ordinary-fan", email="ordinary-fan@example.com", password=cls.password
        )
        cls.inactive_supporter = CustomUser.objects.create_user(
            username="inactive-supporter", email="inactive-supporter@example.com", password=cls.password,
            is_active=False,
        )
        cls.staff_wrong_role = CustomUser.objects.create_user(
            username="staff-fan",
            email="staff-fan@example.com",
            password=cls.password,
            role=CustomUser.Role.USER,
            is_staff=True,
        )
        cls.inactive_admin = CustomUser.objects.create_user(
            username="inactive-admin",
            email="inactive-admin@example.com",
            password=cls.password,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
            is_active=False,
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="admin-managed-manager",
            email="admin-managed-manager@example.com",
            password=cls.password,
            role=CustomUser.Role.MANAGER,
        )
        cls.other_manager_user = CustomUser.objects.create_user(
            username="occupied-manager",
            email="occupied-manager@example.com",
            password=cls.password,
            role=CustomUser.Role.MANAGER,
        )
        cls.team = Team.objects.create(
            local_name="North", team_name="Stars", slug="north-stars", description="Northern club"
        )
        cls.open_team = Team.objects.create(local_name="Open", team_name="Orcas", slug="open-orcas")
        cls.occupied_team = Team.objects.create(
            local_name="Busy", team_name="Bees", slug="busy-bees"
        )
        cls.archived_team = Team.objects.create(
            local_name="Old", team_name="Owls", slug="old-owls", status=Team.Status.ARCHIVED
        )
        cls.manager = ManagerProfile.objects.create(
            user=cls.manager_user, legacy_manager_id=22001, team=cls.team
        )
        cls.other_manager = ManagerProfile.objects.create(
            user=cls.other_manager_user, legacy_manager_id=22002, team=cls.occupied_team
        )
        cls.player = Player.objects.create(
            first_name="Penny", last_name="Player", position=Player.Position.WING,
            jersey_number=9, team=cls.team,
        )
        cls.reserve = Player.objects.create(
            first_name="Rory", last_name="Reserve", position=Player.Position.CENTRE,
            jersey_number=10, team=cls.team,
        )
        ActiveSlot.objects.create(team=cls.team, slot_number=1, player=cls.player)
        cls.draft = Announcement.objects.create(
            title="Draft bulletin", body="Draft body", status=Announcement.Status.DRAFT, author=cls.admin
        )
        cls.published = Announcement.objects.create(
            title="Published bulletin", body="Published body", status=Announcement.Status.PUBLISHED,
            author=cls.admin, published_at=timezone.now(),
        )
        AuditLog.objects.create(
            actor=cls.admin, action="BASE_EVENT", entity_type="TEAM", entity_id=str(cls.team.id)
        )

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def authenticate(self, user=None):
        self.client.force_authenticate(user or self.admin)

    def user_payload(self, **changes):
        payload = {
            "username": "created-user",
            "email": "CREATED-USER@example.com",
            "first_name": "Created",
            "last_name": "User",
            "role": "USER",
            "is_active": True,
            "password": "Created-user-passphrase-2026!",
            "password_confirm": "Created-user-passphrase-2026!",
        }
        payload.update(changes)
        return payload

    def test_custom_admin_permissions_and_builtin_admin_absence(self):
        self.assertEqual(self.client.get("/api/admin/dashboard/").status_code, 401)
        self.assertEqual(self.client.get("/internal-django-admin/").status_code, 404)
        for denied_user in (self.supporter, self.staff_wrong_role, self.inactive_admin):
            self.authenticate(denied_user)
            self.assertEqual(self.client.get("/api/admin/dashboard/").status_code, 403)
        self.authenticate()
        dashboard = self.client.get("/api/admin/dashboard/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("recent_audit", dashboard.data)
        self.assertFalse(self.admin.is_superuser)

    def test_real_admin_cookie_mutation_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get("/api/csrf/").data["csrfToken"]
        login = client.post(
            "/api/admin/auth/login/",
            {"identifier": self.admin.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        payload = {"local_name": "Cookie", "team_name": "Crabs", "description": "CSRF test", "status": "ACTIVE", "accent_color": "#123456"}
        self.assertEqual(client.post("/api/admin/teams/", payload, format="json").status_code, 403)
        created = client.post(
            "/api/admin/teams/", payload, format="json", HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(created.status_code, 201)
        self.assertTrue(AuditLog.objects.filter(action="ADMIN_LOGIN", actor=self.admin).exists())

    def test_user_filters_invalid_pagination_and_updates(self):
        self.authenticate()
        searched = self.client.get("/api/admin/users/?q=ordinary&role=USER&status=ACTIVE")
        inactive = self.client.get("/api/admin/users/?status=INACTIVE")
        invalid = self.client.get("/api/admin/users/?page=bad&page_size=bad")
        clamped = self.client.get("/api/admin/users/?page=-4&page_size=500")
        self.assertEqual(searched.data["results"][0]["id"], self.supporter.id)
        self.assertEqual({user["id"] for user in inactive.data["results"]}, {self.inactive_supporter.id, self.inactive_admin.id})
        self.assertEqual(invalid.data["page_size"], 10)
        self.assertEqual(clamped.data["page"], 1)
        self.assertEqual(clamped.data["page_size"], 100)

        updated = self.client.patch(
            f"/api/admin/users/{self.supporter.id}/", {"is_active": False, "phone_number": "0400000000"}, format="json"
        )
        missing = self.client.patch("/api/admin/users/999999/", {"is_active": False}, format="json")
        self_deactivate = self.client.patch(
            f"/api/admin/users/{self.admin.id}/", {"is_active": 0}, format="json"
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self_deactivate.status_code, 400)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_admin_can_create_supporter_manager_but_cannot_provision_administrators(self):
        self.authenticate()
        supporter = self.client.post("/api/admin/users/", self.user_payload(), format="json")
        manager = self.client.post(
            "/api/admin/users/",
            self.user_payload(
                username="created-manager", email="created-manager@example.com",
                role="MANAGER", legacy_manager_id=33001,
            ),
            format="json",
        )
        administrator = self.client.post(
            "/api/admin/users/",
            self.user_payload(
                username="created-admin", email="created-admin@example.com", role="ADMIN"
            ),
            format="json",
        )

        self.assertEqual(supporter.status_code, 201)
        self.assertEqual(supporter.data["email"], "created-user@example.com")
        self.assertEqual(manager.status_code, 201)
        self.assertTrue(ManagerProfile.objects.filter(user_id=manager.data["id"], legacy_manager_id=33001).exists())
        self.assertEqual(administrator.status_code, 400)
        self.assertFalse(CustomUser.objects.filter(username="created-admin").exists())

    def test_admin_user_creation_validates_password_role_and_uniqueness(self):
        self.authenticate()
        missing_manager_id = self.client.post(
            "/api/admin/users/",
            self.user_payload(role="MANAGER"),
            format="json",
        )
        invalid_user_id = self.client.post(
            "/api/admin/users/",
            self.user_payload(legacy_manager_id=44001),
            format="json",
        )
        duplicate_manager_id = self.client.post(
            "/api/admin/users/",
            self.user_payload(
                username="duplicate-manager", email="duplicate-manager@example.com",
                role="MANAGER", legacy_manager_id=self.manager.legacy_manager_id,
            ),
            format="json",
        )
        mismatch = self.client.post(
            "/api/admin/users/", self.user_payload(password_confirm="Different-passphrase-2026!"), format="json"
        )
        duplicate_email = self.client.post(
            "/api/admin/users/",
            self.user_payload(username="other-name", email=self.supporter.email.upper()),
            format="json",
        )
        self.assertEqual(missing_manager_id.status_code, 400)
        self.assertEqual(invalid_user_id.status_code, 400)
        self.assertEqual(duplicate_manager_id.status_code, 400)
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(duplicate_email.status_code, 400)

    def test_team_list_create_update_delete_and_not_found_paths(self):
        self.authenticate()
        filtered = self.client.get("/api/admin/teams/?q=North&status=ACTIVE")
        self.assertEqual(filtered.data["results"][0]["id"], self.team.id)

        created = self.client.post(
            "/api/admin/teams/",
            {"local_name": "North-", "team_name": "Stars", "description": "Slug collision", "status": "ACTIVE", "accent_color": "#123456"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["slug"], "north-stars-2")
        updated = self.client.patch(
            f"/api/admin/teams/{created.data['id']}/", {"status": "INACTIVE"}, format="json"
        )
        missing_patch = self.client.patch("/api/admin/teams/999999/", {"status": "INACTIVE"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(missing_patch.status_code, 404)

        deleted = self.client.delete(f"/api/admin/teams/{self.team.id}/")
        missing_delete = self.client.delete("/api/admin/teams/999999/")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(missing_delete.status_code, 404)
        self.manager.refresh_from_db()
        self.player.refresh_from_db()
        self.assertIsNone(self.manager.team)
        self.assertIsNone(self.manager.appointed_at)
        self.assertIsNone(self.player.team)
        self.assertFalse(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertTrue(AuditLog.objects.filter(action="ADMIN_TEAM_DELETE", entity_id=str(self.team.id)).exists())

    def test_manager_list_assignment_withdraw_and_error_paths(self):
        self.authenticate()
        listed = self.client.get("/api/admin/managers/")
        self.assertEqual(len(listed.data), 2)
        missing_manager = self.client.post("/api/admin/managers/999999/assignment/", {}, format="json")
        missing_team = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": 999999}, format="json",
        )
        unknown = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/", {"action": "nonsense"}, format="json"
        )
        occupied = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": self.occupied_team.id}, format="json",
        )
        inactive = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": self.archived_team.id}, format="json",
        )
        assigned = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": self.open_team.id}, format="json",
        )
        withdrawn = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/", {"action": "withdraw"}, format="json"
        )
        self.assertEqual(missing_manager.status_code, 404)
        self.assertEqual(missing_team.status_code, 404)
        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(occupied.status_code, 400)
        self.assertEqual(inactive.status_code, 400)
        self.assertEqual(assigned.status_code, 400)
        self.assertEqual(withdrawn.status_code, 200)
        accepted = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": self.open_team.id}, format="json",
        )
        self.assertEqual(accepted.status_code, 200)

    @patch("administration_panel.views.managers.LeagueService.assign_manager_to_team")
    def test_admin_validation_dictionary_response(self, mocked_assign):
        mocked_assign.side_effect = ValidationError({"team": ["Invalid assignment."]})
        self.authenticate()
        response = self.client.post(
            f"/api/admin/managers/{self.manager.id}/assignment/",
            {"action": "assign", "team_id": self.open_team.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("team", response.data)

    def test_player_filters_create_update_slot_cleanup_delete_and_404(self):
        self.authenticate()
        filtered = self.client.get(
            f"/api/admin/players/?q=Penny&team={self.team.id}&status=ACTIVE"
        )
        self.assertEqual(filtered.data["results"][0]["id"], self.player.id)
        created = self.client.post(
            "/api/admin/players/",
            {
                "first_name": "Created", "last_name": "Player", "position": "Forward",
                "jersey_number": 44, "team": self.open_team.id, "status": "ACTIVE",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        harmless = self.client.patch(
            f"/api/admin/players/{self.player.id}/", {"first_name": "Updated"}, format="json"
        )
        suspended = self.client.patch(
            f"/api/admin/players/{self.player.id}/", {"status": Player.Status.SUSPENDED}, format="json"
        )
        missing_patch = self.client.patch("/api/admin/players/999999/", {"status": "INJURED"}, format="json")
        self.assertEqual(harmless.status_code, 200)
        self.assertEqual(suspended.status_code, 200)
        self.assertEqual(missing_patch.status_code, 404)
        self.assertFalse(ActiveSlot.objects.filter(player=self.player).exists())

        deleted = self.client.delete(f"/api/admin/players/{created.data['id']}/")
        missing_delete = self.client.delete("/api/admin/players/999999/")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(missing_delete.status_code, 404)

    def test_player_editor_updates_all_fields_and_clears_optional_fields(self):
        self.authenticate()
        url = f"/api/admin/players/{self.player.id}/"
        response = self.client.patch(url, {
            "first_name": "Edited", "last_name": "Name", "position": "Forward",
            "jersey_number": 99, "team": self.open_team.id, "status": "ACTIVE",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.player.refresh_from_db()
        self.assertEqual(str(self.player), "Edited Name")
        self.assertEqual(self.player.position_id, Player.Position.FORWARD)
        self.assertEqual(self.player.jersey_number, 99)
        self.assertEqual(self.player.team_id, self.open_team.id)
        self.assertFalse(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertTrue(AuditLog.objects.filter(
            action="ADMIN_PLAYER_UPDATE", entity_id=str(self.player.id), actor=self.admin,
        ).exists())
        cleared = self.client.patch(url, {
            "team": None, "jersey_number": None, "status": "INJURED",
        }, format="json")
        self.assertEqual(cleared.status_code, 200)
        self.player.refresh_from_db()
        self.assertIsNone(self.player.team_id)
        self.assertIsNone(self.player.jersey_number)
        self.assertEqual(self.player.status_id, Player.Status.INJURED)

    def test_player_editor_rejects_invalid_fields_without_mutation(self):
        self.authenticate()
        url = f"/api/admin/players/{self.player.id}/"
        for invalid in [
            {"first_name": "   "}, {"last_name": ""}, {"first_name": "x" * 81},
            {"jersey_number": 0}, {"jersey_number": 100}, {"jersey_number": 1.5},
            {"position": "Invalid"}, {"status": "Invalid"}, {"team": 999999},
        ]:
            with self.subTest(invalid=invalid):
                response = self.client.patch(url, invalid, format="json")
                self.assertEqual(response.status_code, 400)
        self.player.refresh_from_db()
        self.assertEqual(self.player.first_name, "Penny")
        self.assertEqual(self.player.jersey_number, 9)
        self.assertTrue(ActiveSlot.objects.filter(player=self.player).exists())
        self.assertFalse(AuditLog.objects.filter(action="ADMIN_PLAYER_UPDATE").exists())

    def test_announcement_status_filter_publish_create_patch_delete_and_404(self):
        self.authenticate()
        drafts = self.client.get("/api/admin/announcements/?status=DRAFT")
        self.assertEqual([row["id"] for row in drafts.data["results"]], [self.draft.id])
        created_draft = self.client.post(
            "/api/admin/announcements/",
            {"title": "Created draft", "body": "Body", "status": Announcement.Status.DRAFT},
            format="json",
        )
        created_published = self.client.post(
            "/api/admin/announcements/",
            {"title": "Created public", "body": "Body", "status": Announcement.Status.PUBLISHED},
            format="json",
        )
        self.assertEqual(created_draft.status_code, 201)
        self.assertIsNone(created_draft.data["published_at"])
        self.assertIsNotNone(created_published.data["published_at"])

        published = self.client.patch(
            f"/api/admin/announcements/{self.draft.id}/",
            {"status": Announcement.Status.PUBLISHED}, format="json",
        )
        republished = self.client.patch(
            f"/api/admin/announcements/{self.published.id}/",
            {"body": "Updated public body", "status": Announcement.Status.PUBLISHED}, format="json",
        )
        missing_patch = self.client.patch(
            "/api/admin/announcements/999999/", {"status": "ARCHIVED"}, format="json"
        )
        self.assertIsNotNone(published.data["published_at"])
        self.assertEqual(republished.status_code, 200)
        self.assertEqual(missing_patch.status_code, 404)

        deleted = self.client.delete(f"/api/admin/announcements/{created_draft.data['id']}/")
        missing_delete = self.client.delete("/api/admin/announcements/999999/")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(missing_delete.status_code, 404)

    def test_announcement_editor_updates_content_and_preserves_publication_metadata(self):
        self.authenticate()
        published_at = self.published.published_at
        response = self.client.patch(
            f"/api/admin/announcements/{self.published.id}/",
            {"title": "Edited headline", "body": "Edited message\nSecond line", "status": "PUBLISHED"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.published.refresh_from_db()
        self.assertEqual(self.published.title, "Edited headline")
        self.assertEqual(self.published.body, "Edited message\nSecond line")
        self.assertEqual(self.published.author_id, self.admin.id)
        self.assertEqual(self.published.published_at, published_at)
        self.assertTrue(AuditLog.objects.filter(
            action="ADMIN_ANNOUNCEMENT_UPDATE", entity_id=str(self.published.id), actor=self.admin,
        ).exists())
        for state in ["ARCHIVED", "DRAFT", "PUBLISHED"]:
            with self.subTest(state=state):
                changed = self.client.patch(
                    f"/api/admin/announcements/{self.published.id}/",
                    {"status": state}, format="json",
                )
                self.assertEqual(changed.status_code, 200)
                self.published.refresh_from_db()
                self.assertEqual(self.published.status, state)
                self.assertEqual(self.published.published_at, published_at)

    def test_announcement_editor_rejects_invalid_fields_without_mutation(self):
        self.authenticate()
        for invalid in [
            {"title": ""}, {"title": "   "}, {"title": "x" * 161},
            {"body": ""}, {"body": "   "}, {"status": "INVALID"},
        ]:
            with self.subTest(invalid=invalid):
                response = self.client.patch(
                    f"/api/admin/announcements/{self.draft.id}/", invalid, format="json",
                )
                self.assertEqual(response.status_code, 400)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "Draft bulletin")
        self.assertEqual(self.draft.body, "Draft body")
        self.assertEqual(self.draft.status, "DRAFT")
        self.assertIsNone(self.draft.published_at)
        self.assertFalse(AuditLog.objects.filter(action="ADMIN_ANNOUNCEMENT_UPDATE").exists())

    def test_audit_search_and_action_filters(self):
        self.authenticate()
        by_actor = self.client.get("/api/admin/audit/?q=operations-admin")
        by_entity = self.client.get(f"/api/admin/audit/?q={self.team.id}")
        by_action = self.client.get("/api/admin/audit/?action=BASE")
        self.assertGreaterEqual(by_actor.data["count"], 1)
        self.assertGreaterEqual(by_entity.data["count"], 1)
        self.assertEqual(by_action.data["results"][0]["action"], "BASE_EVENT")
