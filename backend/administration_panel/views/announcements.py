"""Announcements views for the administrator application."""

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.audit import audit, edit_changes, edit_snapshot
from core.models import Announcement
from core.permissions import IsPlatformAdmin
from core.serializers.announcements import (
    AnnouncementSerializer,
    AnnouncementWriteSerializer,
)


class AdminAnnouncementListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = Announcement.objects.select_related("author")
        state = request.query_params.get("status", "").strip().upper()
        if state in Announcement.Status.values:
            queryset = queryset.filter(status=state)
        return paginated_response(request, queryset, AnnouncementSerializer)

    @transaction.atomic
    def post(self, request):
        serializer = AnnouncementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        published_at = (
            timezone.now()
            if serializer.validated_data.get("status")
            == Announcement.Status.PUBLISHED
            else None
        )
        announcement = serializer.save(
            author=request.user,
            published_at=published_at,
        )
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_CREATE",
            "ANNOUNCEMENT",
            announcement.id,
        )
        return Response(
            AnnouncementSerializer(announcement).data,
            status=status.HTTP_201_CREATED,
        )


class AdminAnnouncementDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    @transaction.atomic
    def patch(self, request, announcement_id):
        announcement = Announcement.objects.select_for_update().filter(
            pk=announcement_id,
        ).first()
        if not announcement:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = AnnouncementWriteSerializer(
            announcement,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        before = edit_snapshot(announcement)
        if (
            serializer.validated_data.get("status")
            == Announcement.Status.PUBLISHED
            and not announcement.published_at
        ):
            announcement.published_at = timezone.now()
        announcement = serializer.save()
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_UPDATE",
            "ANNOUNCEMENT",
            announcement.id,
            changes=edit_changes(before, announcement),
        )
        return Response(AnnouncementSerializer(announcement).data)

    @transaction.atomic
    def delete(self, request, announcement_id):
        announcement = Announcement.objects.select_for_update().filter(
            pk=announcement_id,
        ).first()
        if not announcement:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        title = announcement.title
        announcement.delete()
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_DELETE",
            "ANNOUNCEMENT",
            announcement_id,
            title=title,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
