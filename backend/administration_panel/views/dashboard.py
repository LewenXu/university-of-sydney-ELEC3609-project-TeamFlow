"""Dashboard views for the administrator application."""

from django.db.models import Count
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import ActiveSlot, AuditLog, CustomUser, ManagerProfile, Player, Team
from core.permissions import IsPlatformAdmin
from core.serializers.audit import AuditLogSerializer
from core.serializers.teams import TeamSerializer


class AdminDashboardView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        team_rows = Team.objects.annotate(
            player_count=Count("players", distinct=True),
            active_count=Count("active_slots", distinct=True),
        ).order_by("-player_count")[:6]
        recent = AuditLog.objects.select_related("actor")[:8]
        return Response({
            "stats": {
                "users": CustomUser.objects.count(),
                "active_users": CustomUser.objects.filter(
                    is_active=True,
                ).count(),
                "teams": Team.objects.count(),
                "players": Player.objects.count(),
                "managers": ManagerProfile.objects.count(),
                "active_lineup": ActiveSlot.objects.count(),
                "open_teams": Team.objects.filter(
                    manager_profile__isnull=True,
                    status=Team.Status.ACTIVE,
                ).count(),
            },
            "user_roles": [
                {
                    "role": CustomUser.Role(row["role"]).name,
                    "value": row["value"],
                }
                for row in (
                    CustomUser.objects.values("role")
                    .annotate(value=Count("id"))
                    .order_by("role")
                )
            ],
            "player_statuses": [
                {
                    "status": Player.Status(row["status"]).name,
                    "value": row["value"],
                }
                for row in (
                    Player.objects.values("status")
                    .annotate(value=Count("id"))
                    .order_by("status")
                )
            ],
            "team_capacity": TeamSerializer(
                team_rows,
                many=True,
                context={"request": request},
            ).data,
            "recent_audit": AuditLogSerializer(recent, many=True).data,
        })
