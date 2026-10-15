import math

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError

from core.auth_utils import audit, authenticate_identifier, set_auth_cookies
from core.models import (
    ActiveSlot,
    Announcement,
    AuditLog,
    CustomUser,
    ManagerProfile,
    Player,
    Team,
)
from core.permissions import IsPlatformAdmin
from core.serializers import (
    AdminPlayerWriteSerializer,
    AdminUserCreateSerializer,
    AdminUserUpdateSerializer,
    AnnouncementSerializer,
    AnnouncementWriteSerializer,
    AuditLogSerializer,
    LoginSerializer,
    ManagerSerializer,
    PlayerSerializer,
    TeamSerializer,
    TeamWriteSerializer,
    UserSerializer,
    validate_object_payload,
)
from core.services import LeagueService


def _pagination(
    request,
    queryset,
    serializer_class,
    *,
    context=None,
    default_size=10,
):
    try:
        page_number = max(
            1,
            int(request.query_params.get("page", 1)),
        )
        page_size = min(
            100,
            max(
                5,
                int(request.query_params.get("page_size", default_size)),
            ),
        )
    except (TypeError, ValueError):
        page_number, page_size = 1, default_size

    paginator = Paginator(queryset, page_size)
    page = paginator.get_page(page_number)
    serializer = serializer_class(
        page.object_list,
        many=True,
        context=context or {"request": request},
    )
    return Response({
        "results": serializer.data,
        "count": paginator.count,
        "page": page.number,
        "page_size": page_size,
        "total_pages": max(1, paginator.num_pages),
        "has_next": page.has_next(),
        "has_previous": page.has_previous(),
    })


def _validation_response(error):
    if hasattr(error, "message_dict"):
        return Response(
            error.message_dict,
            status=status.HTTP_400_BAD_REQUEST,
        )
    messages = getattr(error, "messages", [str(error)])
    return Response(
        {"detail": messages[0]},
        status=status.HTTP_400_BAD_REQUEST,
    )


class AdminLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, error = authenticate_identifier(
            serializer.validated_data["identifier"],
            serializer.validated_data["password"],
        )
        if error == "locked":
            return Response(
                {"detail": "Account temporarily locked."},
                status=status.HTTP_423_LOCKED,
            )
        if not user:
            return Response(
                {"detail": "Invalid administrator credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if (
            not user.is_active
            or not user.is_staff
            or user.role != CustomUser.Role.ADMIN
        ):
            return Response(
                {"detail": "This account has no control-panel access."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        response = Response(UserSerializer(user).data)
        try:
            set_auth_cookies(response, user)
        except TokenError:
            return Response(
                {"detail": "This account is no longer active."},
                status=status.HTTP_403_FORBIDDEN,
            )
        AuditLog.objects.create(
            actor=user,
            action="ADMIN_LOGIN",
            entity_type="USER",
            entity_id=str(user.id),
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return response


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


class AdminUserListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = (
            CustomUser.objects.filter(
                role__in=[
                    CustomUser.Role.USER,
                    CustomUser.Role.MANAGER,
                ],
            )
            .select_related("manager_profile")
            .order_by("-date_joined")
        )
        query = request.query_params.get("q", "").strip()
        role = request.query_params.get("role", "").strip().upper()
        state = request.query_params.get("status", "").strip().upper()
        if query:
            queryset = queryset.filter(
                Q(username__icontains=query)
                | Q(email__icontains=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
            )
        if role in CustomUser.Role.names:
            queryset = queryset.filter(role=CustomUser.Role[role])
        if state == "ACTIVE":
            queryset = queryset.filter(is_active=True)
        elif state == "INACTIVE":
            queryset = queryset.filter(is_active=False)
        return _pagination(request, queryset, UserSerializer)

    def post(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit(
            request,
            "ADMIN_USER_CREATE",
            "USER",
            user.id,
            role=user.role,
        )
        return Response(
            UserSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class AdminUserDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request, user_id):
        user = (
            CustomUser.objects.select_related("manager_profile")
            .filter(
                pk=user_id,
                role__in=[
                    CustomUser.Role.USER,
                    CustomUser.Role.MANAGER,
                ],
            )
            .first()
        )
        if not user:
            return Response(
                {"detail": "Supporter or manager account not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(UserSerializer(user).data)

    @transaction.atomic
    def patch(self, request, user_id):
        user = CustomUser.objects.select_for_update().filter(
            pk=user_id,
        ).first()
        if not user:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if user.role not in [
            CustomUser.Role.USER,
            CustomUser.Role.MANAGER,
        ]:
            return Response(
                {
                    "detail": (
                        "Only supporter and manager accounts "
                        "can be managed here."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = AdminUserUpdateSerializer(
            user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit(
            request,
            "ADMIN_USER_UPDATE",
            "USER",
            user.id,
            fields=list(serializer.validated_data),
        )
        return Response(UserSerializer(user).data)


class AdminTeamListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = Team.objects.select_related(
            "manager_profile__user",
        ).annotate(
            player_count=Count("players", distinct=True),
            active_count=Count("active_slots", distinct=True),
        ).order_by("local_name", "team_name")

        query = request.query_params.get("q", "").strip()
        state = request.query_params.get("status", "").strip().upper()
        if query:
            queryset = queryset.filter(
                Q(local_name__icontains=query)
                | Q(team_name__icontains=query)
            )
        if state in Team.Status.names:
            queryset = queryset.filter(status=Team.Status[state])
        return _pagination(request, queryset, TeamSerializer)

    def post(self, request):
        serializer = TeamWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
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
        team = Team.objects.select_related(
            "manager_profile__user",
        ).filter(pk=team_id).first()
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
        team = serializer.save()
        audit(
            request,
            "ADMIN_TEAM_UPDATE",
            "TEAM",
            team.id,
            fields=list(serializer.validated_data),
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


class AdminManagerListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        managers = ManagerProfile.objects.select_related("user", "team")
        return Response(
            ManagerSerializer(
                managers,
                many=True,
                context={"request": request},
            ).data
        )


class AdminManagerAssignmentView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, manager_id):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.filter(pk=manager_id).first()
        if not manager:
            return Response(
                {"detail": "Manager not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        action = request.data.get("action", "assign")
        try:
            if action == "withdraw":
                LeagueService.withdraw_manager(manager)
                audit(
                    request,
                    "ADMIN_MANAGER_WITHDRAW",
                    "MANAGER",
                    manager.id,
                )
            elif action in ["assign", "replace"]:
                team_id = request.data.get("team_id")
                if isinstance(team_id, bool) or not (
                    isinstance(team_id, int)
                    or (
                        isinstance(team_id, str)
                        and team_id.isdigit()
                    )
                ):
                    return Response(
                        {"detail": "Team ID must be a valid integer."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                team = Team.objects.filter(pk=team_id).first()
                if not team:
                    return Response(
                        {"detail": "Team not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )
                if action == "replace":
                    LeagueService.replace_team_manager(manager, team)
                else:
                    LeagueService.assign_manager_to_team(manager, team)
                audit(
                    request,
                    (
                        "ADMIN_MANAGER_REPLACE"
                        if action == "replace"
                        else "ADMIN_MANAGER_ASSIGN"
                    ),
                    "MANAGER",
                    manager.id,
                    team_id=team.id,
                )
            else:
                return Response(
                    {"detail": "Unsupported action."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        except DjangoValidationError as exc:
            return _validation_response(exc)
        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "An appointment changed concurrently. "
                        "Refresh before trying again."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        manager.refresh_from_db()
        return Response(
            ManagerSerializer(
                manager,
                context={"request": request},
            ).data
        )


class AdminPlayerListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = (
            Player.objects.select_related("team", "position", "status")
            .prefetch_related("active_slot")
        )
        query = request.query_params.get("q", "").strip()
        team_id = request.query_params.get("team", "").strip()
        state = request.query_params.get("status", "").strip().upper()
        if query:
            queryset = queryset.filter(
                Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(position__label__icontains=query)
            )
        if team_id.isdigit():
            queryset = queryset.filter(team_id=int(team_id))
        if state in Player.Status.names:
            queryset = queryset.filter(status_id=Player.Status[state])
        return _pagination(request, queryset, PlayerSerializer)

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

    def patch(self, request, player_id):
        player = Player.objects.filter(pk=player_id).first()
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
        player = serializer.save()
        audit(
            request,
            "ADMIN_PLAYER_UPDATE",
            "PLAYER",
            player.id,
            fields=list(serializer.validated_data),
        )
        return Response(PlayerSerializer(player).data)

    def delete(self, request, player_id):
        player = Player.objects.filter(pk=player_id).first()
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


class AdminAnnouncementListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = Announcement.objects.select_related("author")
        state = request.query_params.get("status", "").strip().upper()
        if state in Announcement.Status.values:
            queryset = queryset.filter(status=state)
        return _pagination(request, queryset, AnnouncementSerializer)

    def post(self, request):
        serializer = AnnouncementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        published_at = (
            timezone.now()
            if serializer.validated_data.get("status")
            == Announcement.Status.PUBLISHED
            else None
        )
        announcement = serializer.save(
            author=request.user,
            published_at=published_at,
        )
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_CREATE",
            "ANNOUNCEMENT",
            announcement.id,
        )
        return Response(
            AnnouncementSerializer(announcement).data,
            status=status.HTTP_201_CREATED,
        )


class AdminAnnouncementDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    def patch(self, request, announcement_id):
        announcement = Announcement.objects.filter(
            pk=announcement_id,
        ).first()
        if not announcement:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = AnnouncementWriteSerializer(
            announcement,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        if (
            serializer.validated_data.get("status")
            == Announcement.Status.PUBLISHED
            and not announcement.published_at
        ):
            announcement.published_at = timezone.now()
        announcement = serializer.save()
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_UPDATE",
            "ANNOUNCEMENT",
            announcement.id,
        )
        return Response(AnnouncementSerializer(announcement).data)

    def delete(self, request, announcement_id):
        announcement = Announcement.objects.filter(
            pk=announcement_id,
        ).first()
        if not announcement:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        title = announcement.title
        announcement.delete()
        audit(
            request,
            "ADMIN_ANNOUNCEMENT_DELETE",
            "ANNOUNCEMENT",
            announcement_id,
            title=title,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminAuditListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        queryset = AuditLog.objects.select_related("actor")
        query = request.query_params.get("q", "").strip()
        action = request.query_params.get("action", "").strip()
        if query:
            queryset = queryset.filter(
                Q(actor__username__icontains=query)
                | Q(actor__email__icontains=query)
                | Q(entity_type__icontains=query)
                | Q(entity_id__icontains=query)
            )
        if action:
            queryset = queryset.filter(action__icontains=action)
        return _pagination(
            request,
            queryset,
            AuditLogSerializer,
            default_size=20,
        )