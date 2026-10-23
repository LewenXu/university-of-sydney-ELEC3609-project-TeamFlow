"""Auth views for the administrator application."""

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError

from core.api.auth import login_response
from core.auth_utils import authenticate_identifier
from core.models import AuditLog, CustomUser
from core.serializers.auth import LoginSerializer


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

        try:
            response = login_response(user)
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
