"""Teams serializers for the league application."""

from django.db import IntegrityError, transaction
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from core.models import Favourite, Team
from core.serializers.fields import EnumNameField
from core.serializers.players import ActiveSlotSerializer, PlayerSerializer


class TeamSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    manager = serializers.SerializerMethodField()
    player_count = serializers.SerializerMethodField()
    active_count = serializers.SerializerMethodField()
    is_favourite = serializers.SerializerMethodField()
    status = EnumNameField(Team.Status, read_only=True)

    class Meta:
        model = Team
        fields = [
            "id",
            "local_name",
            "team_name",
            "display_name",
            "slug",
            "description",
            "accent_color",
            "status",
            "founded_year",
            "manager",
            "player_count",
            "active_count",
            "is_favourite",
            "created_at",
            "updated_at",
        ]

    def get_display_name(self, obj):
        return str(obj)

    def get_manager(self, obj):
        profile = getattr(obj, "manager_profile", None)

        if not profile:
            return None

        return {
            "id": profile.id,
            "legacy_manager_id": profile.legacy_manager_id,
            "name": profile.user.display_name,
        }

    def get_player_count(self, obj):
        annotated = getattr(obj, "player_count", None)
        return annotated if annotated is not None else obj.players.count()

    def get_active_count(self, obj):
        annotated = getattr(obj, "active_count", None)

        return (
            annotated
            if annotated is not None
            else obj.active_slots.count()
        )

    def get_is_favourite(self, obj):
        request = self.context.get("request")

        if not request or not request.user.is_authenticated:
            return False

        prefetched = getattr(obj, "viewer_favourites", None)

        if prefetched is not None:
            return bool(prefetched)

        return Favourite.objects.filter(
            user=request.user,
            team=obj,
        ).exists()


class TeamDetailSerializer(TeamSerializer):
    players = PlayerSerializer(many=True, read_only=True)
    active_slots = ActiveSlotSerializer(many=True, read_only=True)

    class Meta(TeamSerializer.Meta):
        fields = TeamSerializer.Meta.fields + ["players", "active_slots"]


class TeamWriteSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(
        required=False,
        allow_blank=True,
        max_length=180,
        validators=[
            UniqueValidator(
                queryset=Team.objects.all(),
                message="A team with this slug already exists.",
            )
        ],
    )
    status = EnumNameField(Team.Status, required=True)
    accent_color = serializers.RegexField(
        r"^#[0-9A-Fa-f]{6}$",
        max_length=7,
        required=True,
    )

    class Meta:
        model = Team
        fields = [
            "local_name",
            "team_name",
            "slug",
            "description",
            "accent_color",
            "status",
            "founded_year",
        ]

    def validate(self, attrs):
        if (
            (not self.instance and not attrs.get("slug"))
            or ("slug" in attrs and not attrs["slug"])
        ):
            local_name = attrs.get(
                "local_name",
                getattr(self.instance, "local_name", ""),
            )
            team_name = attrs.get(
                "team_name",
                getattr(self.instance, "team_name", ""),
            )

            base = (slugify(f"{local_name}-{team_name}") or "team")[:170]
            candidate = base
            suffix = 2

            existing = Team.objects.all()

            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)

            while existing.filter(slug=candidate).exists():
                candidate = f"{base}-{suffix}"
                suffix += 1

            attrs["slug"] = candidate

        return attrs

    @staticmethod
    def _attempted_values(source, validated_data):
        """Unique values this write would store, falling back to the row."""
        return {
            "slug": validated_data.get("slug", source.slug),
            "local_name": validated_data.get(
                "local_name",
                source.local_name,
            ),
            "team_name": validated_data.get(
                "team_name",
                source.team_name,
            ),
        }

    @staticmethod
    def _raise_conflicts(
        *,
        slug,
        local_name,
        team_name,
        instance_id=None,
    ):
        """Report unique team values another request has already stored.

        Covers the slug and the ``unique_team_identity`` constraint on the
        local name / team name pair.
        """
        existing = Team.objects.all()

        if instance_id is not None:
            existing = existing.exclude(pk=instance_id)

        errors = {}

        if existing.filter(slug=slug).exists():
            errors["slug"] = ["A team with this slug already exists."]

        if existing.filter(
            local_name=local_name,
            team_name=team_name,
        ).exists():
            errors["non_field_errors"] = [
                "The fields local_name, team_name must make a unique set.",
            ]

        if errors:
            raise serializers.ValidationError(errors)

    def create(self, validated_data):
        # A blank, unsaved Team supplies the model defaults for any value
        # the payload omits.
        attempted = self._attempted_values(Team(), validated_data)

        try:
            with transaction.atomic():
                self._raise_conflicts(**attempted)

                return super().create(validated_data)

        except IntegrityError:
            # Inspect conflicts only after the failed write has rolled back.
            self._raise_conflicts(**attempted)
            raise

    def update(self, instance, validated_data):
        instance_id = instance.pk
        attempted = self._attempted_values(instance, validated_data)

        try:
            with transaction.atomic():
                locked = Team.objects.select_for_update().get(
                    pk=instance_id,
                )

                attempted = self._attempted_values(locked, validated_data)
                self._raise_conflicts(
                    **attempted,
                    instance_id=instance_id,
                )

                return super().update(locked, validated_data)

        except IntegrityError:
            # Rollback also preserves manager appointment changes.
            self._raise_conflicts(
                **attempted,
                instance_id=instance_id,
            )
            raise
