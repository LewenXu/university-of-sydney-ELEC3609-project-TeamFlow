"""Reusable read queries for league API representations."""

from django.db.models import Count, Prefetch

from .models import Favourite, Team


def team_queryset(user=None):
    """Build team cards for an optional viewer without depending on HTTP."""
    queryset = Team.objects.select_related("manager_profile__user").annotate(
        player_count=Count("players", distinct=True),
        active_count=Count("active_slots", distinct=True),
    )
    if user and user.is_authenticated:
        queryset = queryset.prefetch_related(
            Prefetch(
                "favourited_by",
                queryset=Favourite.objects.filter(user=user),
                to_attr="viewer_favourites",
            )
        )
    return queryset
