from django.urls import path

from .views.announcements import (
    AdminAnnouncementDetailView,
    AdminAnnouncementListView,
)
from .views.audit import (
    AdminAuditListView,
    AdminAuditExportView,
)
from .views.auth import (
    AdminLoginView,
)
from .views.dashboard import (
    AdminDashboardView,
)
from .views.managers import (
    AdminManagerAssignmentView,
    AdminManagerListView,
)
from .views.players import (
    AdminPlayerDetailView,
    AdminPlayerListView,
)
from .views.teams import (
    AdminTeamDetailView,
    AdminTeamListView,
)
from .views.users import (
    AdminUserDetailView,
    AdminUserListView,
)


app_name = "administration_panel"

urlpatterns = [
    path("auth/login/", AdminLoginView.as_view(), name="login"),
    path("dashboard/", AdminDashboardView.as_view(), name="dashboard"),
    path("users/", AdminUserListView.as_view(), name="users"),
    path("users/<int:user_id>/", AdminUserDetailView.as_view(), name="user-detail"),
    path("teams/", AdminTeamListView.as_view(), name="teams"),
    path("teams/<int:team_id>/", AdminTeamDetailView.as_view(), name="team-detail"),
    path("managers/", AdminManagerListView.as_view(), name="managers"),
    path("managers/<int:manager_id>/assignment/", AdminManagerAssignmentView.as_view(), name="manager-assignment"),
    path("players/", AdminPlayerListView.as_view(), name="players"),
    path("players/<int:player_id>/", AdminPlayerDetailView.as_view(), name="player-detail"),
    path("announcements/", AdminAnnouncementListView.as_view(), name="announcements"),
    path("announcements/<int:announcement_id>/", AdminAnnouncementDetailView.as_view(), name="announcement-detail"),
    path("audit/export/", AdminAuditExportView.as_view(), name="audit-export"),
    path("audit/", AdminAuditListView.as_view(), name="audit"),
]
