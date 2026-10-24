"""Players views for the administrator application."""

from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.audit import audit, edit_changes, edit_snapshot
from core.models import Player
from core.permissions import IsPlatformAdmin
from core.queries import player_directory_queryset
from core.serializers.fields import parse_positive_integer
from core.serializers.players import AdminPlayerWriteSerializer, PlayerSerializer


class AdminPlayerListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = player_directory_queryset()
        query = request.query_params.get("q", "").strip()
        team_id = request.query_params.get("team", "").strip()
        state = request.query_params.get("status", "").strip().upper()
        if query:
            queryset = queryset.filter(
                Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(position__label__icontains=query)
            )
        if team_id:
            team_id = parse_positive_integer(
                team_id,
                field_name="team",
            )
            queryset = queryset.filter(team_id=team_id)
        if state in Player.Status.names:
            queryset = queryset.filter(status_id=Player.Status[state])
        return paginated_response(request, queryset, PlayerSerializer)

    @transaction.atomic
    def post(self, request):
        serializer = AdminPlayerWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        player = serializer.save()
        audit(
            request,
            "ADMIN_PLAYER_CREATE",
            "PLAYER",
            player.id,
            team_id=player.team_id,
        )
        return Response(
            PlayerSerializer(player).data,
            status=status.HTTP_201_CREATED,
        )


class AdminPlayerDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    @transaction.atomic
    def patch(self, request, player_id):
        player = Player.objects.select_for_update().filter(pk=player_id).first()
        if not player:
            return Response(
                {"detail": "Player not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = AdminPlayerWriteSerializer(
            player,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        before = edit_snapshot(player)
        player = serializer.save()
        audit(
            request,
            "ADMIN_PLAYER_UPDATE",
            "PLAYER",
            player.id,
            changes=edit_changes(before, player),
        )
        return Response(PlayerSerializer(player).data)

    @transaction.atomic
    def delete(self, request, player_id):
        player = Player.objects.select_for_update().filter(pk=player_id).first()
        if not player:
            return Response(
                {"detail": "Player not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        label = str(player)
        player.delete()
        audit(
            request,
            "ADMIN_PLAYER_DELETE",
            "PLAYER",
            player_id,
            label=label,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
