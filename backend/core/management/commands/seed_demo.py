from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import ActiveSlot, Announcement, CustomUser, ManagerProfile, Player, PlayerStatus, PositionType, Team


TEAMS = [
    (1, "Ultimo", "Eels", "ultimo-eels", "#0ea5e9", 1982, "Fast transitions, disciplined defence and a proud inner-city supporter base."),
    (2, "Chippendale", "Panthers", "chippendale-panthers", "#8b5cf6", 1991, "A fearless development club known for athletic line breaks and emerging talent."),
    (3, "Haymarket", "Storm", "haymarket-storm", "#14b8a6", 1998, "High-tempo rugby built around structure, resilience and late-game composure."),
    (4, "Town Hall", "Titans", "town-hall-titans", "#f59e0b", 2007, "A central-city club combining experienced leadership with an ambitious young roster."),
    (5, "Surry Hills", "Sharks", "surry-hills-sharks", "#ef4444", 1967, "Relentless pressure, direct running and one of the league's most energetic crowds."),
    (6, "Broadway", "Bulldogs", "broadway-bulldogs", "#2563eb", 1935, "A tradition-rich organisation rebuilding through defence, culture and local pathways."),
    (7, "Wynyard", "Warriors", "wynyard-warriors", "#22c55e", 1995, "Creative attack and powerful forwards representing the harbour business district."),
]

MANAGERS = [
    (12345, "Davey", "Dyer", 1),
    (1, "Aziz", "Shavershian", 4),
    (34896, "Head", "Hunterz", 5),
    (678, "Lee", "Yeoreum", 7),
    (912, "Dahyun", "Kim", None),
]

PLAYERS = [
    (1, "Ethan", "Lockyer", "Fullback", 1), (2, "Lucas", "Inglis", "Wing", 1),
    (3, "Max", "Thurston", "Centre", 1), (4, "Noah", "Smith", "Halfback", 1),
    (5, "Kai", "Fittler", "Forward", 1), (6, "Leo", "Tallis", "Wing", 1),
    (7, "Isaac", "Slater", "Centre", 1), (8, "Owen", "Minichiello", "Fullback", 2),
    (9, "Liam", "Hodges", "Forward", 2), (10, "Caleb", "Hayne", "Halfback", 2),
    (11, "Ryan", "Burgess", "Centre", 2), (12, "Mason", "Carney", "Wing", 2),
    (13, "Zac", "Marshall", "Forward", 2), (14, "Nathan", "Gasnier", "Fullback", 3),
    (15, "Finn", "Gallen", "Wing", 3), (16, "Jake", "Civoniceva", "Centre", 3),
    (17, "Connor", "Watmough", "Forward", 3), (18, "Daniel", "Kennedy", "Halfback", 3),
    (19, "Aiden", "Meninga", "Wing", 3), (20, "Xavier", "Webcke", "Forward", 3),
    (21, "Elijah", "Pearce", "Centre", 4), (22, "Arlo", "Williams", "Fullback", 4),
    (23, "Hunter", "Johns", "Halfback", 4), (24, "Thomas", "Lewis", "Forward", 4),
    (25, "Jayden", "Chambers", "Wing", 4), (26, "Blake", "Walker", "Centre", 4),
    (27, "Joshua", "Stewart", "Forward", 4), (28, "Cooper", "Morris", "Wing", 4),
    (29, "Eli", "Lane", "Halfback", 5), (30, "Jordan", "Jennings", "Centre", 5),
    (31, "Tyler", "Barrett", "Fullback", 5), (32, "Jaxon", "Boyd", "Wing", 5),
    (33, "Luca", "Douglas", "Forward", 5), (34, "Riley", "Martin", "Centre", 6),
    (35, "Nathaniel", "Reynolds", "Fullback", 6), (36, "Charlie", "Morgan", "Wing", 6),
    (37, "Isaiah", "Baker", "Halfback", 6), (38, "Miles", "Ferguson", "Forward", 6),
    (39, "Zane", "Bryant", "Centre", 7), (40, "Archie", "Wade", "Wing", None),
    (41, "Sebastian", "Day", "Halfback", None), (42, "Grayson", "Hancock", "Forward", 7),
    (43, "Leon", "Preston", "Centre", None), (44, "Ezekiel", "Rowe", "Fullback", 7),
    (45, "Jude", "Doyle", "Wing", 7), (46, "Asher", "Fleming", "Centre", 7),
    (47, "Carter", "O'Connor", "Forward", 7), (48, "Anthony", "Hughes", "Halfback", 7),
    (49, "Joel", "King", "Fullback", 7), (50, "Micah", "Sutton", "Wing", 7),
    (51, "Reuben", "Armstrong", "Forward", None), (52, "Tingrui", "Chen", "Centre", None),
]

ACTIVE_SLOTS = [
    (1, 1, 1), (1, 2, 2), (1, 3, 3), (1, 4, 4), (1, 5, 5),
    (2, 1, 8), (2, 2, 9), (2, 3, 10), (2, 4, 11), (2, 5, 12),
    (3, 1, 14), (3, 2, 15), (3, 3, 16), (3, 4, 17), (3, 5, 18),
    (4, 1, 21), (4, 2, 22), (4, 3, 23), (4, 4, 24), (4, 5, 25),
    (5, 1, 29), (5, 2, 30), (5, 3, 31), (5, 4, 32), (5, 5, 33),
    (6, 1, 34), (6, 2, 35), (6, 3, 36), (6, 4, 37), (6, 5, 38),
    (7, 1, 39), (7, 2, 42), (7, 3, 44), (7, 4, 45), (7, 5, 46),
]


class Command(BaseCommand):
    help = "Idempotently load the original A-system data plus demo platform accounts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="Reset the documented demo-account passwords even if users already exist.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if settings.IS_PRODUCTION:
            raise CommandError(
                "seed_demo creates publicly documented passwords and is disabled in production. "
                "Use create_web_admin and create application data through the website."
            )
        for code, label in Player.Position.choices:
            PositionType.objects.get_or_create(pk=code, defaults={"label": label})
        for code, label in Player.Status.choices:
            PlayerStatus.objects.get_or_create(pk=code, defaults={"label": label})
        position_codes = {label: code for code, label in Player.Position.choices}
        teams = {}
        for pk, local_name, team_name, slug, accent, founded, description in TEAMS:
            team, _ = Team.objects.update_or_create(
                pk=pk,
                defaults={
                    "local_name": local_name,
                    "team_name": team_name,
                    "slug": slug,
                    "accent_color": accent,
                    "founded_year": founded,
                    "description": description,
                    "status": Team.Status.ACTIVE,
                },
            )
            teams[pk] = team

        admin = self._user(
            "admin",
            "admin@teamflow.demo",
            "Alex",
            "Morgan",
            CustomUser.Role.ADMIN,
            "Admin@12345",
            reset=options["reset_passwords"],
            is_staff=True,
            is_superuser=False,
        )
        self._user(
            "supporter",
            "fan@teamflow.demo",
            "Jamie",
            "Taylor",
            CustomUser.Role.USER,
            "Fan@12345",
            reset=options["reset_passwords"],
        )

        for legacy_id, first_name, last_name, team_id in MANAGERS:
            user = self._user(
                f"manager{legacy_id}",
                f"manager{legacy_id}@teamflow.demo",
                first_name,
                last_name,
                CustomUser.Role.MANAGER,
                "Manager@123",
                reset=options["reset_passwords"],
            )
            ManagerProfile.objects.update_or_create(
                legacy_manager_id=legacy_id,
                defaults={"user": user, "team": teams.get(team_id)},
            )

        for pk, first_name, last_name, position, team_id in PLAYERS:
            Player.objects.update_or_create(
                pk=pk,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "position_id": position_codes[position],
                    "team": teams.get(team_id),
                    "status_id": Player.Status.ACTIVE,
                    "jersey_number": ((pk - 1) % 30) + 1,
                },
            )

        for team_id, slot_number, player_id in ACTIVE_SLOTS:
            ActiveSlot.objects.update_or_create(
                team=teams[team_id],
                slot_number=slot_number,
                defaults={"player": Player.objects.get(pk=player_id)},
            )

        announcements = [
            (
                "TeamFlow 2.0 is live",
                "The original team-management workflow now has supporter accounts, live team discovery, secure manager tools and an independent operations console.",
            ),
            (
                "Round operations update",
                "Managers should confirm their five-player active lineup before the Friday operations cut-off.",
            ),
            (
                "Community spotlight",
                "This week we celebrate the volunteers and supporters who keep every local club moving.",
            ),
        ]
        for title, body in announcements:
            Announcement.objects.update_or_create(
                title=title,
                defaults={
                    "body": body,
                    "status": Announcement.Status.PUBLISHED,
                    "author": admin,
                    "published_at": timezone.now(),
                },
            )

        self.stdout.write(self.style.SUCCESS("TeamFlow demo data is ready."))

    def _user(self, username, email, first_name, last_name, role, password, *, reset, **flags):
        user, created = CustomUser.objects.update_or_create(
            email=email,
            defaults={
                "username": username,
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "is_active": True,
                **flags,
            },
        )
        if created or reset or not user.has_usable_password():
            user.set_password(password)
            user.save(update_fields=["password"])
        return user
