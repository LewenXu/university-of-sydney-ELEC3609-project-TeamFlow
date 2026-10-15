from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Prefetch, Q
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .auth_utils import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    audit,
    authenticate_identifier,
    clear_auth_cookies,
    revoke_token_session,
    rotate_session_tokens,
    set_auth_cookies,
    set_token_cookies,
)
from .authentication import enforce_csrf
from .external_api import MatchdayWeatherService
from .models import (
    ActiveSlot,
    Announcement,
    CustomUser,
    Favourite,
    ManagerProfile,
    Player,
    Team,
)
from .permissions import IsManager, IsSupporter
from .serializers import (
    AnnouncementSerializer,
    LoginSerializer,
    ManagerSerializer,
    PlayerSerializer,
    RegisterSerializer,
    TeamDetailSerializer,
    TeamSerializer,
    UserSerializer,
    validate_object_payload,
)
from .services import LeagueService


def _team_queryset(request=None):
    queryset = Team.objects.select_related("manager_profile__user").annotate(
        player_count=Count("players", distinct=True),
        active_count=Count("active_slots", distinct=True),
    )
    if request and request.user.is_authenticated:
        queryset = queryset.prefetch_related(
            Prefetch(
                "favourited_by",
                queryset=Favourite.objects.filter(user=request.user),
                to_attr="viewer_favourites",
            )
        )
    return queryset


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


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfCookieView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return Response({
            "status": "ok",
            "database": "connected",
            "time": timezone.now(),
        })


class MatchdayWeatherView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(MatchdayWeatherService.get_conditions())


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        response = Response(
            UserSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )
        set_auth_cookies(response, user)
        audit(
            request,
            "REGISTER",
            "USER",
            user.id,
            actor_override=user,
            email=user.email,
        )
        return response


class LoginView(APIView):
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
                {
                    "detail": (
                        "Account temporarily locked after repeated failed "
                        "logins. Try again in 15 minutes."
                    ),
                },
                status=status.HTTP_423_LOCKED,
            )
        if not user:
            return Response(
                {"detail": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"detail": "This account is inactive."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.is_staff or user.role == CustomUser.Role.ADMIN:
            return Response(
                {
                    "detail": (
                        "Administrators must use the independent "
                        "control-panel login."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        response = Response(UserSerializer(user).data)
        try:
            set_auth_cookies(response, user)
        except TokenError:
            return Response(
                {"detail": "This account is inactive."},
                status=status.HTTP_403_FORBIDDEN,
            )
        audit(request, "LOGIN", "USER", user.id, actor_override=user)
        return response


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        validate_object_payload(request.data)
        header_auth = JWTAuthentication()
        header = header_auth.get_header(request)
        if header is None and (
            request.COOKIES.get(ACCESS_COOKIE)
            or request.COOKIES.get(REFRESH_COOKIE)
        ):
            enforce_csrf(request)

        actor = None
        # Explicit Bearer credentials identify the session being ended.
        # Cookie sessions use access first, then refresh if access expired.
        candidates = []
        if header is not None:
            try:
                candidates.append((
                    AccessToken,
                    header_auth.get_raw_token(header),
                ))
            except AuthenticationFailed:
                pass
        else:
            candidates = [
                (AccessToken, request.COOKIES.get(ACCESS_COOKIE)),
                (
                    RefreshToken,
                    request.COOKIES.get(REFRESH_COOKIE)
                    or request.data.get("refresh"),
                ),
            ]

        for token_class, raw_token in candidates:
            if not raw_token:
                continue
            try:
                token = token_class(raw_token)
                actor = revoke_token_session(token)
                if isinstance(token, RefreshToken):
                    token.blacklist()
                break
            except TokenError:
                pass

        if actor:
            audit(
                request,
                "LOGOUT",
                "USER",
                actor.id,
                actor_override=actor,
            )
        response = Response(status=status.HTTP_205_RESET_CONTENT)
        clear_auth_cookies(response)
        return response


class TokenRefreshCookieView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        validate_object_payload(request.data)
        if request.COOKIES.get(REFRESH_COOKIE):
            enforce_csrf(request)
        raw_refresh = (
            request.COOKIES.get(REFRESH_COOKIE)
            or request.data.get("refresh")
        )
        if not raw_refresh:
            return Response(
                {"detail": "Refresh token is missing."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            access, refresh = rotate_session_tokens(raw_refresh)
        except TokenError:
            response = Response(
                {"detail": "Refresh token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_auth_cookies(response)
            return response

        response = Response({"message": "Tokens refreshed."})
        set_token_cookies(response, access, refresh)
        return response


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Identity is available to all roles; profile writes are limited
        # to the Supporter workflow in FR-AUTH-03 and FR-SUP-02.
        if self.request.method == "PATCH":
            return [IsSupporter()]
        return super().get_permissions()

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit(request, "UPDATE_PROFILE", "USER", user.id)
        return Response(UserSerializer(user).data)


class HomeSummaryView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        teams = _team_queryset(request).filter(status=Team.Status.ACTIVE)
        announcements = Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
        )[:3]
        return Response({
            "stats": {
                "teams": Team.objects.filter(
                    status=Team.Status.ACTIVE,
                ).count(),
                "players": Player.objects.exclude(
                    status=Player.Status.RELEASED,
                ).count(),
                "active_lineup": ActiveSlot.objects.count(),
                "supporters": CustomUser.objects.filter(
                    role=CustomUser.Role.USER,
                    is_active=True,
                ).count(),
            },
            "featured_teams": TeamSerializer(
                teams,
                many=True,
                context={"request": request},
            ).data,
            "announcements": AnnouncementSerializer(
                announcements,
                many=True,
            ).data,
        })


class TeamListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        queryset = _team_queryset(request).filter(
            status=Team.Status.ACTIVE,
        )
        query = request.query_params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(local_name__icontains=query)
                | Q(team_name__icontains=query)
                | Q(description__icontains=query)
            )
        return Response(
            TeamSerializer(
                queryset,
                many=True,
                context={"request": request},
            ).data
        )


class TeamDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        team = (
            _team_queryset(request)
            .prefetch_related("players", "active_slots__player")
            .filter(slug=slug, status=Team.Status.ACTIVE)
            .first()
        )
        if not team:
            return Response(
                {"detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            TeamDetailSerializer(
                team,
                context={"request": request},
            ).data
        )


class AnnouncementListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        rows = Announcement.objects.filter(
            status=Announcement.Status.PUBLISHED,
        )
        return Response(AnnouncementSerializer(rows, many=True).data)


class FavouriteListView(APIView):
    permission_classes = [IsSupporter]

    def get(self, request):
        teams = _team_queryset(request).filter(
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


class ManagerDashboardView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        manager = ManagerProfile.objects.select_related(
            "user",
            "team",
        ).get(user=request.user)
        available = _team_queryset(request).filter(
            manager_profile__isnull=True,
            status=Team.Status.ACTIVE,
        )
        payload = {
            "manager": ManagerSerializer(
                manager,
                context={"request": request},
            ).data,
            "available_teams": TeamSerializer(
                available,
                many=True,
                context={"request": request},
            ).data,
            "metrics": {
                "players": 0,
                "active": 0,
                "waitlist": 0,
                "open_teams": available.count(),
            },
        }
        if manager.team and manager.team.status == Team.Status.ACTIVE:
            players = manager.team.players.all()
            active = manager.team.active_slots.count()
            payload["metrics"].update(
                players=players.count(),
                active=active,
                waitlist=players.count() - active,
            )
        return Response(payload)


class ManagerTeamAssignmentView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.get(user=request.user)
        action = request.data.get("action")
        try:
            if action == "withdraw":
                old_team = manager.team
                LeagueService.withdraw_manager(manager)
                audit(
                    request,
                    "MANAGER_WITHDRAW",
                    "TEAM",
                    old_team.id if old_team else "",
                )
                return Response({
                    "message": "You have withdrawn from the team.",
                })
            if action == "assign":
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
                LeagueService.assign_manager_to_team(manager, team)
                audit(request, "MANAGER_ASSIGN", "TEAM", team.id)
                return Response({
                    "message": f"You now manage {team}.",
                })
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


class ManagerRosterView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        manager = ManagerProfile.objects.select_related(
            "team",
        ).get(user=request.user)
        if not manager.team or manager.team.status != Team.Status.ACTIVE:
            return Response(
                {"detail": "Choose a team before managing players."},
                status=status.HTTP_409_CONFLICT,
            )
        players = (
            manager.team.players
            .select_related("team", "position", "status")
            .prefetch_related("active_slot")
        )
        active_by_slot = {
            slot.slot_number: slot
            for slot in manager.team.active_slots.select_related("player")
        }
        slots = []
        for number in range(1, 6):
            slot = active_by_slot.get(number)
            slots.append({
                "slot_number": number,
                "player": PlayerSerializer(slot.player).data if slot else None,
            })
        waitlist = [
            player
            for player in players
            if not hasattr(player, "active_slot")
        ]
        return Response({
            "team": TeamSerializer(
                _team_queryset(request).get(pk=manager.team_id),
                context={"request": request},
            ).data,
            "active_slots": slots,
            "waitlist": PlayerSerializer(waitlist, many=True).data,
            "all_players": PlayerSerializer(players, many=True).data,
        })


class ManagerPlayerCreateView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        serializer = PlayerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        manager = ManagerProfile.objects.get(user=request.user)
        try:
            player = LeagueService.sign_player(
                manager,
                serializer.validated_data,
            )
        except DjangoValidationError as exc:
            return _validation_response(exc)
        audit(
            request,
            "PLAYER_SIGN",
            "PLAYER",
            player.id,
            team_id=player.team_id,
        )
        return Response(
            PlayerSerializer(player).data,
            status=status.HTTP_201_CREATED,
        )


class ManagerLineupView(APIView):
    permission_classes = [IsManager]

    def post(self, request):
        validate_object_payload(request.data)
        manager = ManagerProfile.objects.get(user=request.user)
        try:
            values = [
                request.data.get("player_id", 0),
                request.data.get("slot_number", 0),
            ]
            if any(
                isinstance(value, bool)
                or not (
                    isinstance(value, int)
                    or (
                        isinstance(value, str)
                        and value.isdigit()
                    )
                )
                for value in values
            ):
                raise ValueError("Integer IDs are required.")
            slot = LeagueService.assign_active_slot(
                manager,
                int(values[0]),
                int(values[1]),
            )
        except (ValueError, TypeError):
            return Response(
                {"detail": "Player and slot must be valid integers."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except DjangoValidationError as exc:
            return _validation_response(exc)
        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "The lineup changed while this request was being "
                        "processed. Refresh and choose an empty slot."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        audit(
            request,
            "LINEUP_ASSIGN",
            "PLAYER",
            slot.player_id,
            slot=slot.slot_number,
        )
        return Response({
            "message": "Active lineup updated.",
            "slot_number": slot.slot_number,
        })


class ManagerReturnWaitlistView(APIView):
    permission_classes = [IsManager]

    def post(self, request, player_id):
        manager = ManagerProfile.objects.get(user=request.user)
        try:
            player = LeagueService.return_to_waitlist(
                manager,
                player_id,
            )
        except DjangoValidationError as exc:
            return _validation_response(exc)
        audit(request, "PLAYER_WAITLIST", "PLAYER", player.id)
        return Response({
            "message": f"{player} returned to the waitlist.",
        })