"""Teams views for the administrator application."""

from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.audit import audit, edit_changes, edit_snapshot
from core.models import Team
from core.permissions import IsPlatformAdmin
from core.queries import team_queryset
from core.serializers.teams import TeamSerializer, TeamWriteSerializer


class AdminTeamListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = team_queryset(request.user).order_by("local_name", "team_name")

        query = request.query_params.get("q", "").strip()
        state = request.query_params.get("status", "").strip().upper()
        if query:
            queryset = queryset.filter(
                Q(local_name__icontains=query)
                | Q(team_name__icontains=query)
            )
        if state in Team.Status.names:
            queryset = queryset.filter(status=Team.Status[state])
        return paginated_response(request, queryset, TeamSerializer)

    def post(self, request):
        serializer = TeamWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            team = serializer.save()
            audit(request, "ADMIN_TEAM_CREATE", "TEAM", team.id)
            team.player_count = 0
            team.active_count = 0
            return Response(
                TeamSerializer(team, context={"request": request}).data,
                status=status.HTTP_201_CREATED,
            )


class AdminTeamDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request, team_id):
        team = team_queryset(request.user).filter(pk=team_id).first()
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            TeamSerializer(team, context={"request": request}).data
        )

    @transaction.atomic
    def patch(self, request, team_id):
        team = Team.objects.select_for_update().filter(
            pk=team_id,
        ).first()
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = TeamWriteSerializer(
            team,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        before = edit_snapshot(team)
        team = serializer.save()
        audit(
            request,
            "ADMIN_TEAM_UPDATE",
            "TEAM",
            team.id,
            changes=edit_changes(before, team),
        )
        return Response(
            TeamSerializer(team, context={"request": request}).data
        )

    @transaction.atomic
    def delete(self, request, team_id):
        team = Team.objects.filter(pk=team_id).first()
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        label = str(team)
        team.delete()
        audit(
            request,
            "ADMIN_TEAM_DELETE",
            "TEAM",
            team_id,
            label=label,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
