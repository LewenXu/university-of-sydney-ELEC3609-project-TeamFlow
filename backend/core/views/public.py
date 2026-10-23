"""Public views for the league application."""

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import ActiveSlot, Announcement, CustomUser, Player, Team
from core.queries import team_queryset
from core.serializers.announcements import AnnouncementSerializer
from core.serializers.teams import TeamDetailSerializer, TeamSerializer


class HomeSummaryView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        teams = team_queryset(request.user).filter(status=Team.Status.ACTIVE)
        announcements = Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
        )[:3]
        return Response({
            "stats": {
                "teams": Team.objects.filter(
                    status=Team.Status.ACTIVE,
                ).count(),
                "players": Player.objects.exclude(
                    status=Player.Status.RELEASED,
                ).count(),
                "active_lineup": ActiveSlot.objects.count(),
                "supporters": CustomUser.objects.filter(
                    role=CustomUser.Role.USER,
                    is_active=True,
                ).count(),
            },
            "featured_teams": TeamSerializer(
                teams,
                many=True,
                context={"request": request},
            ).data,
            "announcements": AnnouncementSerializer(
                announcements,
                many=True,
            ).data,
        })


class TeamListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        queryset = team_queryset(request.user).filter(
            status=Team.Status.ACTIVE,
        )
        query = request.query_params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(local_name__icontains=query)
                | Q(team_name__icontains=query)
                | Q(description__icontains=query)
            )
        return Response(
            TeamSerializer(
                queryset,
                many=True,
                context={"request": request},
            ).data
        )


class TeamDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        team = (
            team_queryset(request.user)
            .prefetch_related("players", "active_slots__player")
            .filter(slug=slug, status=Team.Status.ACTIVE)
            .first()
        )
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            TeamDetailSerializer(
                team,
                context={"request": request},
            ).data
        )


class AnnouncementListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        rows = Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
        )
        return Response(AnnouncementSerializer(rows, many=True).data)
