"""Players serializers for the league application."""

from django.db import transaction
from rest_framework import serializers

from core.models import ActiveSlot, Player
from core.serializers.fields import EnumNameField


class PlayerSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    team_name = serializers.SerializerMethodField()
    active_slot = serializers.SerializerMethodField()
    position = EnumNameField(
        Player.Position,
        use_label=True,
        source="position_id",
    )
    status = EnumNameField(
        Player.Status,
        source="status_id",
        read_only=True,
    )
    joined_at = serializers.DateTimeField(
        source="created_at",
        read_only=True,
    )

    class Meta:
        model = Player
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "position",
            "jersey_number",
            "team",
            "team_name",
            "status",
            "active_slot",
            "created_at",
            "joined_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "team",
            "team_name",
            "active_slot",
            "created_at",
            "joined_at",
            "updated_at",
        ]

    def get_full_name(self, obj):
        return str(obj)

    def get_team_name(self, obj):
        return str(obj.team) if obj.team else None

    def get_active_slot(self, obj):
        slot = getattr(obj, "active_slot", None)
        return slot.slot_number if slot else None


class ActiveSlotSerializer(serializers.ModelSerializer):
    player = PlayerSerializer(read_only=True)

    class Meta:
        model = ActiveSlot
        fields = ["slot_number", "player", "updated_at"]


class AdminPlayerWriteSerializer(serializers.ModelSerializer):
    position = EnumNameField(
        Player.Position,
        use_label=True,
        source="position_id",
    )
    status = EnumNameField(
        Player.Status,
        source="status_id",
        required=False,
        default=Player.Status.ACTIVE,
    )

    class Meta:
        model = Player
        fields = [
            "first_name",
            "last_name",
            "position",
            "jersey_number",
            "team",
            "status",
        ]

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = Player.objects.select_for_update().get(pk=instance.pk)
        return super().update(instance, validated_data)


class ManagerPlayerWriteSerializer(AdminPlayerWriteSerializer):
    """Managers edit personal/squad details, never club ownership."""

    class Meta(AdminPlayerWriteSerializer.Meta):
        fields = [
            "first_name", "last_name", "position", "jersey_number", "status",
        ]

    def to_internal_value(self, data):
        if isinstance(data, dict) and any(
            field in data for field in ("team", "team_id", "id")
        ):
            raise serializers.ValidationError({
                "detail": "Club ownership and player identity cannot be changed here.",
            })
        return super().to_internal_value(data)
