"""Announcements serializers for the league application."""

from rest_framework import serializers

from core.models import Announcement


class AnnouncementWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["title", "body", "status"]


class AnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "body",
            "status",
            "author",
            "author_name",
            "created_at",
            "published_at",
        ]
        read_only_fields = ["author", "created_at", "published_at"]

    def get_author_name(self, obj):
        return obj.author.display_name if obj.author else "TeamFlow"
