from unittest.mock import patch

from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIClient

from core.models import AuditLog, CustomUser, ManagerProfile, Team
from core.serializers import TeamWriteSerializer


class TeamSlugValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = CustomUser.objects.create_user(
            username="slug-admin",
            email="slug-admin@example.com",
            role=CustomUser.Role.ADMIN,
            is_staff=True,
        )

        cls.existing = Team.objects.create(
            local_name="North",
            team_name="Stars",
            slug="north-stars",
        )

        cls.target = Team.objects.create(
            local_name="South",
            team_name="Owls",
            slug="south-owls",
        )

        manager_user = CustomUser.objects.create_user(
            username="slug-manager",
            email="slug-manager@example.com",
            role=CustomUser.Role.MANAGER,
        )

        cls.manager = ManagerProfile.objects.create(
            user=manager_user,
            legacy_manager_id=77001,
            team=cls.target,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)

    def payload(self, **changes):
        data = {
            "local_name": "West",
            "team_name": "Falcons",
            "slug": "west-falcons",
            "accent_color": "#123456",
            "status": "ACTIVE",
        }
        data.update(changes)
        return data

    def test_duplicate_explicit_slug_create_returns_400(self):
        before_count = Team.objects.count()
        before_audit = AuditLog.objects.count()

        response = self.client.post(
            "/api/admin/teams/",
            self.payload(slug=self.existing.slug),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.data)
        self.assertEqual(Team.objects.count(), before_count)
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_duplicate_update_preserves_team_and_appointment(self):
        before_team = Team.objects.filter(
            pk=self.target.pk,
        ).values().get()

        before_manager = ManagerProfile.objects.filter(
            pk=self.manager.pk,
        ).values().get()

        before_audit = AuditLog.objects.count()

        response = self.client.patch(
            f"/api/admin/teams/{self.target.pk}/",
            {
                "slug": self.existing.slug,
                "status": "ARCHIVED",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.data)

        self.assertEqual(
            Team.objects.filter(pk=self.target.pk).values().get(),
            before_team,
        )
        self.assertEqual(
            ManagerProfile.objects.filter(
                pk=self.manager.pk,
            ).values().get(),
            before_manager,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_unchanged_own_slug_is_allowed(self):
        response = self.client.patch(
            f"/api/admin/teams/{self.target.pk}/",
            {
                "slug": self.target.slug,
                "description": "Updated",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.target.refresh_from_db()

        self.assertEqual(self.target.slug, "south-owls")
        self.assertEqual(self.target.description, "Updated")

    def test_partial_update_without_slug_preserves_slug(self):
        response = self.client.patch(
            f"/api/admin/teams/{self.target.pk}/",
            {"description": "Description only"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.target.refresh_from_db()

        self.assertEqual(self.target.slug, "south-owls")

    def test_missing_or_blank_slug_is_generated_without_collision(self):
        for index, local_name in enumerate(("North!", "North?")):
            with self.subTest(local_name=local_name):
                data = self.payload(
                    local_name=local_name,
                    team_name="Stars",
                )

                if index == 0:
                    del data["slug"]
                else:
                    data["slug"] = ""

                response = self.client.post(
                    "/api/admin/teams/",
                    data,
                    format="json",
                )

                self.assertEqual(response.status_code, 201)
                self.assertEqual(
                    response.data["slug"],
                    f"north-stars-{index + 2}",
                )

    def test_blank_slug_update_excludes_current_team(self):
        response = self.client.patch(
            f"/api/admin/teams/{self.target.pk}/",
            {"slug": ""},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["slug"], "south-owls")

    def test_invalid_slug_format_or_length_is_rejected(self):
        before_count = Team.objects.count()

        for slug in ("invalid slug!", "x" * 181):
            with self.subTest(slug=slug):
                response = self.client.post(
                    "/api/admin/teams/",
                    self.payload(slug=slug),
                    format="json",
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn("slug", response.data)

        self.assertEqual(Team.objects.count(), before_count)

    def test_create_collision_after_validation_returns_400(self):
        original_validate = TeamWriteSerializer.is_valid
        before_audit = AuditLog.objects.count()

        def validate_before_competitor(serializer, *args, **kwargs):
            result = original_validate(serializer, *args, **kwargs)
            validated_data = serializer.validated_data
            # Simulate another request occupying the slug after validation.
            Team.objects.create(
                local_name="Race",
                team_name="Create winner",
                slug=validated_data["slug"],
            )
            return result

        with patch.object(
            TeamWriteSerializer,
            "is_valid",
            new=validate_before_competitor,
        ):
            response = self.client.post(
                "/api/admin/teams/",
                self.payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.data)
        self.assertFalse(
            Team.objects.filter(local_name="West").exists(),
        )
        self.assertEqual(
            Team.objects.filter(slug="west-falcons").count(),
            1,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_update_collision_after_validation_preserves_state(self):
        original_update = TeamWriteSerializer.update

        before_team = Team.objects.filter(
            pk=self.target.pk,
        ).values().get()

        before_manager = ManagerProfile.objects.filter(
            pk=self.manager.pk,
        ).values().get()

        before_audit = AuditLog.objects.count()

        def update_after_competitor(
            serializer,
            instance,
            validated_data,
        ):
            # The subsequent save must encounter the real SQL constraint.
            Team.objects.create(
                local_name="Race",
                team_name="Update winner",
                slug=validated_data["slug"],
            )
            return original_update(
                serializer,
                instance,
                validated_data,
            )

        with patch.object(
            TeamWriteSerializer,
            "update",
            new=update_after_competitor,
        ):
            response = self.client.patch(
                f"/api/admin/teams/{self.target.pk}/",
                {
                    "slug": "late-collision",
                    "status": "ARCHIVED",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("slug", response.data)

        self.assertEqual(
            Team.objects.filter(pk=self.target.pk).values().get(),
            before_team,
        )
        self.assertEqual(
            ManagerProfile.objects.filter(
                pk=self.manager.pk,
            ).values().get(),
            before_manager,
        )
        self.assertEqual(AuditLog.objects.count(), before_audit)

    def test_unrelated_integrity_error_is_not_mislabeled(self):
        serializer = TeamWriteSerializer(data=self.payload())
        serializer.is_valid(raise_exception=True)

        with patch(
            "core.serializers.teams.Team.objects.create",
            side_effect=IntegrityError("unrelated integrity failure"),
        ):
            with self.assertRaises(IntegrityError):
                serializer.save()

        # The failed write must not leave the surrounding transaction broken.
        self.assertFalse(
            Team.objects.filter(slug="west-falcons").exists(),
        )