from django.test import SimpleTestCase, TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from core.models import (
    ActiveSlot,
    AuditLog,
    CustomUser,
    ManagerProfile,
    Player,
    Team,
)
from core.serializers import MAX_DATABASE_ID, parse_positive_integer


INVALID_IDS = (
    None,
    True,
    False,
    0,
    -1,
    1.0,
    1.5,
    "",
    " ",
    " 1 ",
    "+1",
    "-1",
    "0",
    "1.0",
    "1e2",
    "abc",
    "\u00b2",
    "\u0661",
    "\uff11",
    [],
    {},
    MAX_DATABASE_ID + 1,
    str(MAX_DATABASE_ID + 1),
    "9" * 5000,
    "0" * 64 + "1",
)


class PositiveIntegerTests(SimpleTestCase):
    def test_valid_integers_and_ascii_strings(self):
        for value, expected in (
            (1, 1),
            ("1", 1),
            ("0001", 1),
            ("0" * 63 + "1", 1),
            (MAX_DATABASE_ID, MAX_DATABASE_ID),
            (str(MAX_DATABASE_ID), MAX_DATABASE_ID),
        ):
            with self.subTest(value=value):
                self.assertEqual(
                    parse_positive_integer(value, field_name="team_id"),
                    expected,
                )

    def test_invalid_values_raise_field_validation_error(self):
        for value in INVALID_IDS:
            with self.subTest(value=repr(value)[:80]):
                with self.assertRaises(ValidationError) as raised:
                    parse_positive_integer(value, field_name="team_id")

                self.assertIn("team_id", raised.exception.detail)

    def test_slot_limits(self):
        for value in (1, 5, "1", "05"):
            with self.subTest(value=value):
                self.assertEqual(
                    parse_positive_integer(
                        value,
                        field_name="slot_number",
                        maximum=5,
                    ),
                    int(value),
                )

        for value in (0, 6, "6", True, "\u00b2"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    parse_positive_integer(
                        value,
                        field_name="slot_number",
                        maximum=5,
                    )


class BusinessIDEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username="id-admin",
            email="id-admin@example.com",
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="id-manager",
            email="id-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )
        cls.free_user = CustomUser.objects.create_user(
            username="id-free",
            email="id-free@example.com",
            role=CustomUser.Role.MANAGER,
        )
        cls.supporter = CustomUser.objects.create_user(
            username="id-supporter",
            email="id-supporter@example.com",
        )

        cls.team = Team.objects.create(
            local_name="ID",
            team_name="Owls",
            slug="id-owls",
        )
        cls.free_team = Team.objects.create(
            local_name="ID",
            team_name="Foxes",
            slug="id-foxes",
        )

        cls.manager = ManagerProfile.objects.create(
            user=cls.manager_user,
            legacy_manager_id=89001,
            team=cls.team,
        )
        cls.free_manager = ManagerProfile.objects.create(
            user=cls.free_user,
            legacy_manager_id=89002,
        )

        cls.player = Player.objects.create(
            first_name="ID",
            last_name="Player",
            position_id=Player.Position.FULLBACK,
            team=cls.team,
        )
        cls.other_player = Player.objects.create(
            first_name="Other",
            last_name="Player",
            position_id=Player.Position.WING,
            team=cls.free_team,
        )

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def state(self):
        return {
            model.__name__: list(
                model.objects.order_by("pk").values(),
            )
            for model in (
                ManagerProfile,
                Team,
                Player,
                ActiveSlot,
                AuditLog,
            )
        }

    def assert_invalid_posts(
        self,
        client,
        path,
        body,
        field,
        values=INVALID_IDS,
    ):
        before = self.state()

        for value in values:
            with self.subTest(
                path=path,
                field=field,
                value=repr(value)[:80],
            ):
                response = client.post(
                    path,
                    {**body, field: value},
                    format="json",
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn(field, response.data)
                self.assertEqual(self.state(), before)

        missing = dict(body)
        missing.pop(field, None)
        response = client.post(path, missing, format="json")

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn(field, response.data)
        self.assertEqual(self.state(), before)

    def test_manager_assignment_rejects_invalid_team_ids(self):
        self.assert_invalid_posts(
            self.client_for(self.free_user),
            "/api/manager/team/",
            {"action": "assign"},
            "team_id",
        )

    def test_admin_assign_and_replace_reject_invalid_team_ids(self):
        path = (
            f"/api/admin/managers/{self.free_manager.pk}/assignment/"
        )

        for action in ("assign", "replace"):
            with self.subTest(action=action):
                self.assert_invalid_posts(
                    self.client_for(self.admin),
                    path,
                    {"action": action},
                    "team_id",
                )

    def test_lineup_rejects_invalid_player_ids(self):
        self.assert_invalid_posts(
            self.client_for(self.manager_user),
            "/api/manager/lineup/",
            {"slot_number": 1},
            "player_id",
        )

    def test_lineup_rejects_invalid_slot_numbers(self):
        self.assert_invalid_posts(
            self.client_for(self.manager_user),
            "/api/manager/lineup/",
            {"player_id": self.player.pk},
            "slot_number",
            (*INVALID_IDS, 6, "6"),
        )

    def test_admin_filter_rejects_invalid_nonempty_ids(self):
        client = self.client_for(self.admin)
        before = self.state()

        for value in (
            "\u00b2",
            "\u0661",
            "\uff11",
            "abc",
            "-1",
            "0",
            "1.5",
            "+1",
            str(MAX_DATABASE_ID + 1),
            "9" * 5000,
        ):
            with self.subTest(value=repr(value)[:80]):
                response = client.get(
                    "/api/admin/players/",
                    {"team": value},
                )

                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("team", response.data)
                self.assertEqual(self.state(), before)

    def test_manager_accepts_string_id_and_withdraw_without_id(self):
        client = self.client_for(self.free_user)

        response = client.post(
            "/api/manager/team/",
            {
                "action": "assign",
                "team_id": f"00{self.free_team.pk}",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.free_manager.refresh_from_db()
        self.assertEqual(self.free_manager.team_id, self.free_team.pk)

        response = client.post(
            "/api/manager/team/",
            {"action": "withdraw"},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.free_manager.refresh_from_db()
        self.assertIsNone(self.free_manager.team_id)

    def test_admin_accepts_integer_id(self):
        response = self.client_for(self.admin).post(
            f"/api/admin/managers/{self.free_manager.pk}/assignment/",
            {
                "action": "assign",
                "team_id": self.free_team.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.free_manager.refresh_from_db()
        self.assertEqual(self.free_manager.team_id, self.free_team.pk)

    def test_admin_replace_preserves_appointment_rules(self):
        response = self.client_for(self.admin).post(
            f"/api/admin/managers/{self.free_manager.pk}/assignment/",
            {
                "action": "replace",
                "team_id": str(self.team.pk),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.manager.refresh_from_db()
        self.free_manager.refresh_from_db()
        self.assertIsNone(self.manager.team_id)
        self.assertEqual(self.free_manager.team_id, self.team.pk)

    def test_lineup_accepts_string_ids(self):
        response = self.client_for(self.manager_user).post(
            "/api/manager/lineup/",
            {
                "player_id": str(self.player.pk),
                "slot_number": "05",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(
            ActiveSlot.objects.filter(
                team=self.team,
                player=self.player,
                slot_number=5,
            ).exists(),
        )

    def test_filter_accepts_valid_id_and_empty_filter(self):
        client = self.client_for(self.admin)

        response = client.get(
            "/api/admin/players/",
            {"team": f"00{self.team.pk}"},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            [row["id"] for row in response.data["results"]],
            [self.player.pk],
        )

        for params in ({}, {"team": ""}, {"team": "   "}):
            with self.subTest(params=params):
                response = client.get("/api/admin/players/", params)

                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual(response.data["count"], 2)

    def test_valid_missing_ids_preserve_endpoint_contracts(self):
        before = self.state()

        response = self.client_for(self.free_user).post(
            "/api/manager/team/",
            {
                "action": "assign",
                "team_id": MAX_DATABASE_ID,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 404, response.data)

        response = self.client_for(self.admin).post(
            f"/api/admin/managers/{self.free_manager.pk}/assignment/",
            {
                "action": "assign",
                "team_id": str(MAX_DATABASE_ID),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 404, response.data)

        response = self.client_for(self.manager_user).post(
            "/api/manager/lineup/",
            {
                "player_id": MAX_DATABASE_ID,
                "slot_number": 1,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)

        response = self.client_for(self.admin).get(
            "/api/admin/players/",
            {"team": str(MAX_DATABASE_ID)},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 0)

        self.assertEqual(self.state(), before)

    def test_cross_team_player_is_still_rejected(self):
        before = self.state()

        response = self.client_for(self.manager_user).post(
            "/api/manager/lineup/",
            {
                "player_id": self.other_player.pk,
                "slot_number": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(self.state(), before)

    def test_permissions_are_still_enforced(self):
        before = self.state()

        for user, expected in (
            (None, 401),
            (self.supporter, 403),
        ):
            client = (
                APIClient()
                if user is None
                else self.client_for(user)
            )

            for path, body in (
                (
                    "/api/manager/team/",
                    {"action": "assign", "team_id": "\u00b2"},
                ),
                (
                    "/api/manager/lineup/",
                    {"player_id": "\u00b2", "slot_number": 1},
                ),
                (
                    (
                        f"/api/admin/managers/"
                        f"{self.free_manager.pk}/assignment/"
                    ),
                    {"action": "assign", "team_id": "\u00b2"},
                ),
            ):
                with self.subTest(path=path, expected=expected):
                    response = client.post(
                        path,
                        body,
                        format="json",
                    )
                    self.assertEqual(
                        response.status_code,
                        expected,
                        response.data,
                    )

            response = client.get(
                "/api/admin/players/",
                {"team": "\u00b2"},
            )
            self.assertEqual(
                response.status_code,
                expected,
                response.data,
            )
        self.assertEqual(self.state(), before)
