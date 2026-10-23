"""Favourites views for the league application."""

from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import audit
from core.models import Favourite, Team
from core.permissions import IsSupporter
from core.queries import team_queryset
from core.serializers.teams import TeamSerializer


class FavouriteListView(APIView):
    permission_classes = [IsSupporter]

    def get(self, request):
        teams = team_queryset(request.user).filter(
            favourited_by__user=request.user,
        )
        return Response(
            TeamSerializer(
                teams,
                many=True,
                context={"request": request},
            ).data
        )


class FavouriteToggleView(APIView):
    """Explicit idempotent add/remove; retain the legacy URL class name."""

    permission_classes = [IsSupporter]

    @transaction.atomic
    def post(self, request, team_id):
        team = Team.objects.select_for_update().filter(
            pk=team_id,
            status=Team.Status.ACTIVE,
        ).first()
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        _, created = Favourite.objects.get_or_create(
            user=request.user,
            team=team,
        )
        if created:
            audit(request, "FAVOURITE_ADD", "TEAM", team.id)
        return Response({"team_id": team.id, "is_favourite": True})

    @transaction.atomic
    def delete(self, request, team_id):
        team = Team.objects.filter(pk=team_id).first()
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        removed, _ = Favourite.objects.filter(
            user=request.user,
            team=team,
        ).delete()
        if removed:
            audit(request, "FAVOURITE_REMOVE", "TEAM", team.id)
        return Response({"team_id": team.id, "is_favourite": False})
