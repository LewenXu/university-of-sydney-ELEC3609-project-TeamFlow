from django.urls import path

from . import views


app_name = "administration_panel"

urlpatterns = [
    path("auth/login/", views.AdminLoginView.as_view(), name="login"),
    path("dashboard/", views.AdminDashboardView.as_view(), name="dashboard"),
    path("users/", views.AdminUserListView.as_view(), name="users"),
    path("users/<int:user_id>/", views.AdminUserDetailView.as_view(), name="user-detail"),
    path("teams/", views.AdminTeamListView.as_view(), name="teams"),
    path("teams/<int:team_id>/", views.AdminTeamDetailView.as_view(), name="team-detail"),
    path("managers/", views.AdminManagerListView.as_view(), name="managers"),
    path("managers/<int:manager_id>/assignment/", views.AdminManagerAssignmentView.as_view(), name="manager-assignment"),
    path("players/", views.AdminPlayerListView.as_view(), name="players"),
    path("players/<int:player_id>/", views.AdminPlayerDetailView.as_view(), name="player-detail"),
    path("announcements/", views.AdminAnnouncementListView.as_view(), name="announcements"),
    path("announcements/<int:announcement_id>/", views.AdminAnnouncementDetailView.as_view(), name="announcement-detail"),
    path("audit/", views.AdminAuditListView.as_view(), name="audit"),
]
