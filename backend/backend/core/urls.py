from django.urls import path

from . import views


app_name = "core"

urlpatterns = [
    path("weather/", views.MatchdayWeatherView.as_view(), name="matchday-weather"),
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/token/refresh/", views.TokenRefreshCookieView.as_view(), name="token-refresh"),
    path("auth/me/", views.CurrentUserView.as_view(), name="me"),
    path("home/", views.HomeSummaryView.as_view(), name="home"),
    path("teams/", views.TeamListView.as_view(), name="team-list"),
    path("teams/<slug:slug>/", views.TeamDetailView.as_view(), name="team-detail"),
    path("announcements/", views.AnnouncementListView.as_view(), name="announcement-list"),
    path("favourites/", views.FavouriteListView.as_view(), name="favourites"),
    path("favourites/<int:team_id>/", views.FavouriteToggleView.as_view(), name="favourite-detail"),
    path("favourites/<int:team_id>/toggle/", views.FavouriteToggleView.as_view(), name="favourite-toggle"),
    path("manager/dashboard/", views.ManagerDashboardView.as_view(), name="manager-dashboard"),
    path("manager/team/", views.ManagerTeamAssignmentView.as_view(), name="manager-team"),
    path("manager/roster/", views.ManagerRosterView.as_view(), name="manager-roster"),
    path("manager/players/", views.ManagerPlayerCreateView.as_view(), name="manager-player-create"),
    path("manager/lineup/", views.ManagerLineupView.as_view(), name="manager-lineup"),
    path(
        "manager/players/<int:player_id>/waitlist/",
        views.ManagerReturnWaitlistView.as_view(),
        name="manager-return-waitlist",
    ),
]
