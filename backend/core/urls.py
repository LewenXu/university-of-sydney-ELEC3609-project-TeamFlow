from django.urls import path

from .views.auth import (
    CurrentUserView,
    LoginView,
    LogoutView,
    RegisterView,
    TokenRefreshCookieView,
)
from .views.favourites import (
    FavouriteListView,
    FavouriteToggleView,
)
from .views.managers import (
    ManagerDashboardView,
    ManagerLineupView,
    ManagerPlayerCreateView,
    ManagerPlayerDetailView,
    ManagerReturnWaitlistView,
    ManagerRosterView,
    ManagerTeamAssignmentView,
)
from .views.public import (
    AnnouncementListView,
    HomeSummaryView,
    TeamDetailView,
    TeamListView,
)
from .views.system import (
    MatchdayWeatherView,
)


app_name = "core"

urlpatterns = [
    path("weather/", MatchdayWeatherView.as_view(), name="matchday-weather"),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/token/refresh/", TokenRefreshCookieView.as_view(), name="token-refresh"),
    path("auth/me/", CurrentUserView.as_view(), name="me"),
    path("home/", HomeSummaryView.as_view(), name="home"),
    path("teams/", TeamListView.as_view(), name="team-list"),
    path("teams/<slug:slug>/", TeamDetailView.as_view(), name="team-detail"),
    path("announcements/", AnnouncementListView.as_view(), name="announcement-list"),
    path("favourites/", FavouriteListView.as_view(), name="favourites"),
    path("favourites/<int:team_id>/", FavouriteToggleView.as_view(), name="favourite-detail"),
    path("favourites/<int:team_id>/toggle/", FavouriteToggleView.as_view(), name="favourite-toggle"),
    path("manager/dashboard/", ManagerDashboardView.as_view(), name="manager-dashboard"),
    path("manager/team/", ManagerTeamAssignmentView.as_view(), name="manager-team"),
    path("manager/roster/", ManagerRosterView.as_view(), name="manager-roster"),
    path("manager/players/", ManagerPlayerCreateView.as_view(), name="manager-player-create"),
    path("manager/players/<int:player_id>/", ManagerPlayerDetailView.as_view(), name="manager-player-detail"),
    path("manager/lineup/", ManagerLineupView.as_view(), name="manager-lineup"),
    path(
        "manager/players/<int:player_id>/waitlist/",
        ManagerReturnWaitlistView.as_view(),
        name="manager-return-waitlist",
    ),
]
