"""Read endpoints keep query counts bounded as directory/roster data grows."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from core.models import ActiveSlot, CustomUser, Favourite, ManagerProfile, Player, Team


class ReadQueryEfficiencyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.supporter = CustomUser.objects.create_user(
            username="query-fan", email="query-fan@example.com",
        )
        cls.admin = CustomUser.objects.create_user(
            username="query-admin", email="query-admin@example.com",
            role=CustomUser.Role.ADMIN, is_staff=True,
        )
        cls.manager_user = CustomUser.objects.create_user(
            username="query-manager", email="query-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )
        cls.team = Team.objects.create(
            local_name="Query", team_name="Club", slug="query-club",
        )
        ManagerProfile.objects.create(
            user=cls.manager_user, legacy_manager_id=91601, team=cls.team,
        )
        Favourite.objects.create(user=cls.supporter, team=cls.team)

    def setUp(self):
        self.client = APIClient()

    def grow_roster(self, size):
        for number in range(self.team.players.count(), size):
            player = Player.objects.create(
                first_name=f"Player{number:02}", last_name="Query",
                position_id=Player.Position.WING, team=self.team,
            )
            if number < 5:
                ActiveSlot.objects.create(
                    team=self.team, player=player, slot_number=number + 1,
                )

    def get_with_query_budget(self, url, budget, user=None):
        # Refresh identity outside measurement so cached reverse relations from
        # an earlier request cannot hide permission-layer database work.
        identity = CustomUser.objects.get(pk=user.pk) if user else None
        self.client.force_authenticate(identity)
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(captured), budget, [q["sql"] for q in captured])
        return response.data

    def assert_roster(self, data, size):
        self.assertEqual(data["player_count"], size)
        self.assertEqual(len(data["players"]), size)
        self.assertEqual(data["active_count"], min(size, 5))
        self.assertEqual(len(data["active_slots"]), min(size, 5))
        self.assertEqual(data["manager"]["legacy_manager_id"], 91601)
        slots = {row["player"]["id"]: row["slot_number"] for row in data["active_slots"]}
        for player in data["players"]:
            self.assertEqual(player["team_name"], "Query Club")
            self.assertEqual(player["position"], "Wing")
            self.assertEqual(player["status"], "ACTIVE")
            self.assertEqual(player["active_slot"], slots.get(player["id"]))
        for row in data["active_slots"]:
            self.assertEqual(row["player"]["active_slot"], row["slot_number"])
            self.assertEqual(row["player"]["team_name"], "Query Club")

    def test_anonymous_team_detail_uses_three_queries_for_growing_rosters(self):
        for size in (1, 10, 30):
            with self.subTest(players=size):
                self.grow_roster(size)
                data = self.get_with_query_budget("/api/teams/query-club/", 3)
                self.assert_roster(data, size)
                self.assertFalse(data["is_favourite"])

    def test_authenticated_team_detail_prefetches_only_viewer_favourites(self):
        for size in (1, 10, 30):
            with self.subTest(players=size):
                self.grow_roster(size)
                data = self.get_with_query_budget(
                    "/api/teams/query-club/", 4, self.supporter,
                )
                self.assert_roster(data, size)
                self.assertTrue(data["is_favourite"])
        data = self.get_with_query_budget("/api/teams/query-club/", 4, self.admin)
        self.assertFalse(data["is_favourite"])

    def test_empty_team_detail_keeps_complete_empty_representation(self):
        data = self.get_with_query_budget("/api/teams/query-club/", 3)
        self.assert_roster(data, 0)

    def test_player_directory_uses_two_queries_for_small_and_large_pages(self):
        self.grow_roster(30)
        for page_size in (5, 30):
            with self.subTest(page_size=page_size):
                data = self.get_with_query_budget(
                    f"/api/admin/players/?page_size={page_size}", 2, self.admin,
                )
                self.assertEqual(data["count"], 30)
                self.assertEqual(len(data["results"]), page_size)
                for player in data["results"]:
                    self.assertEqual(player["team_name"], "Query Club")

    def test_player_directory_handles_free_agents_and_non_active_players(self):
        player = Player.objects.create(
            first_name="Free", last_name="Agent", position_id=Player.Position.CENTRE,
            status_id=Player.Status.RELEASED,
        )
        data = self.get_with_query_budget("/api/admin/players/", 2, self.admin)
        row = next(row for row in data["results"] if row["id"] == player.pk)
        self.assertIsNone(row["team_name"])
        self.assertIsNone(row["active_slot"])
        self.assertEqual(row["status"], "RELEASED")

    def test_manager_roster_queries_do_not_grow_with_players(self):
        for size in (1, 10, 30):
            with self.subTest(players=size):
                self.grow_roster(size)
                data = self.get_with_query_budget(
                    "/api/manager/roster/", 6, self.manager_user,
                )
                self.assertEqual(len(data["all_players"]), size)
                self.assertEqual(len(data["active_slots"]), 5)
                self.assertEqual(len(data["waitlist"]), max(size - 5, 0))
                self.assertEqual(
                    sum(row["player"] is not None for row in data["active_slots"]),
                    min(size, 5),
                )

    def test_admin_team_directory_queries_do_not_grow_with_teams(self):
        self.grow_roster(30)
        for size in (1, 30):
            with self.subTest(teams=size):
                for number in range(Team.objects.count(), size):
                    Team.objects.create(
                        local_name="Query", team_name=f"Club{number:02}",
                        slug=f"query-club-{number}",
                    )
                data = self.get_with_query_budget(
                    "/api/admin/teams/?page_size=30", 3, self.admin,
                )
                self.assertEqual(data["count"], size)
                self.assertEqual(len(data["results"]), size)
                self.assertTrue(all(not row["is_favourite"] for row in data["results"]))
                team = next(row for row in data["results"] if row["id"] == self.team.pk)
                self.assertEqual(team["player_count"], 30)
                self.assertEqual(team["active_count"], 5)

    def test_public_directory_counts_and_favourite_flags_remain_correct(self):
        self.grow_roster(30)
        other = Team.objects.create(
            local_name="Other", team_name="Club", slug="other-query-club",
        )
        for user, budget in ((None, 1), (self.supporter, 2)):
            with self.subTest(authenticated=user is not None):
                data = self.get_with_query_budget("/api/teams/", budget, user)
                teams = {row["id"]: row for row in data}
                self.assertEqual(teams[self.team.pk]["player_count"], 30)
                self.assertEqual(teams[self.team.pk]["active_count"], 5)
                self.assertEqual(teams[self.team.pk]["is_favourite"], user is not None)
                self.assertEqual(teams[other.pk]["player_count"], 0)
                self.assertEqual(teams[other.pk]["active_count"], 0)
                self.assertFalse(teams[other.pk]["is_favourite"])

    def test_admin_dashboard_query_budget_is_independent_of_team_count(self):
        self.grow_roster(30)
        for size in (1, 6, 30):
            with self.subTest(teams=size):
                for number in range(Team.objects.count(), size):
                    Team.objects.create(
                        local_name="Dashboard", team_name=f"Club{number:02}",
                        slug=f"dashboard-query-club-{number}",
                    )
                data = self.get_with_query_budget("/api/admin/dashboard/", 12, self.admin)
                self.assertEqual(data["stats"]["teams"], size)
                self.assertEqual(len(data["team_capacity"]), min(size, 6))
                team = data["team_capacity"][0]
                self.assertEqual(team["id"], self.team.pk)
                self.assertEqual(team["player_count"], 30)
                self.assertEqual(team["active_count"], 5)
