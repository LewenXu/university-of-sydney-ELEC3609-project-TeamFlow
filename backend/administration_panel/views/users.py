"""Users views for the administrator application."""

from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.audit import audit
from core.models import CustomUser
from core.permissions import IsPlatformAdmin
from core.serializers.users import (
    AdminUserCreateSerializer,
    AdminUserUpdateSerializer,
    UserSerializer,
)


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
        return paginated_response(request, queryset, UserSerializer)

    def post(self, request):
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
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
