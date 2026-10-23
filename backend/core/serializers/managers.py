"""Managers serializers for the league application."""

from rest_framework import serializers

from core.models import ManagerProfile
from core.serializers.teams import TeamSerializer
from core.serializers.users import UserSerializer


class ManagerSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    team = TeamSerializer(read_only=True)

    class Meta:
        model = ManagerProfile
        fields = [
            "id",
            "legacy_manager_id",
            "user",
            "team",
            "appointed_at",
        ]
