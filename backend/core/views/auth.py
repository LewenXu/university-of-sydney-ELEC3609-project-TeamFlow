"""Auth views for the league application."""

from django.db import transaction

from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from core.api.auth import login_response
from core.audit import audit
from core.auth_utils import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    authenticate_identifier,
    clear_auth_cookies,
    revoke_token_session,
    rotate_session_tokens,
    set_auth_cookies,
    set_token_cookies,
)
from core.authentication import enforce_csrf
from core.models import CustomUser
from core.permissions import IsSupporter
from core.serializers.auth import LoginSerializer
from core.serializers.fields import validate_object_payload
from core.serializers.users import RegisterSerializer, UserSerializer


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

        try:
            response = login_response(user)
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

    @transaction.atomic
    def patch(self, request):
        user = CustomUser.objects.select_for_update().get(pk=request.user.pk)
        serializer = UserSerializer(
            user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        audit(request, "UPDATE_PROFILE", "USER", user.id)
        return Response(UserSerializer(user).data)
