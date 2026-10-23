"""Reusable read queries for league API representations."""

from django.db.models import Count, Prefetch

from .models import ActiveSlot, Favourite, Player, Team


def player_directory_queryset():
    """Load the associations read by PlayerSerializer in one SQL query.

    Position/status are serialized from their foreign-key IDs, so loading
    those reference rows is unnecessary. Both team and active_slot can be
    absent; select_related retains free agents and waitlisted players.
    """
    return Player.objects.select_related("team", "active_slot")


def active_slot_queryset():
    """Load nested PlayerSerializer data for each lineup slot."""
    return ActiveSlot.objects.select_related("player__team", "player__active_slot")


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


def team_detail_queryset(user=None):
    """Load team cards plus both complete and starting rosters in bounded queries.

    Each roster path is serialized independently. Preparing only players
    would still leave the nested active_slots.player representation lazy.
    Filtering visibility and selecting a team remain the caller's job.
    """
    return team_queryset(user).prefetch_related(
        Prefetch("players", queryset=player_directory_queryset()),
        Prefetch("active_slots", queryset=active_slot_queryset()),
    )
