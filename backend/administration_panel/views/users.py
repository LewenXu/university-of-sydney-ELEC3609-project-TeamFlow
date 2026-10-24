"""Users views for the administrator application."""

from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from administration_panel.pagination import paginated_response
from core.audit import audit, edit_changes, edit_snapshot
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
                is_superuser=False,
                role__in=[
                    CustomUser.Role.USER,
                    CustomUser.Role.MANAGER,
                    CustomUser.Role.ADMIN,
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
                is_superuser=False,
                role__in=[
                    CustomUser.Role.USER,
                    CustomUser.Role.MANAGER,
                    CustomUser.Role.ADMIN,
                ],
            )
            .first()
        )
        if not user:
            return Response(
                {"detail": "Account not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(UserSerializer(user).data)

    @transaction.atomic
    def patch(self, request, user_id):
        # Serialize privileged-account changes and recheck the acting admin
        # before locking the target; all account updates share this order.
        admins = list(CustomUser.objects.select_for_update().filter(
            role=CustomUser.Role.ADMIN,
        ).order_by("pk"))
        if not any(actor.pk == request.user.pk and actor.is_active and actor.is_staff for actor in admins):
            return Response({"detail": "An active administrator account is required."}, status=403)
        user = CustomUser.objects.select_for_update().filter(
            pk=user_id,
        ).first()
        if not user:
            return Response(
                {"detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if user.is_superuser:
            return Response({"detail": "Superuser accounts are managed outside this panel."}, status=403)
        serializer = AdminUserUpdateSerializer(
            user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        before = edit_snapshot(user)
        next_role = serializer.validated_data.get("role", user.role)
        next_active = serializer.validated_data.get("is_active", user.is_active)
        if user.pk == request.user.pk and (next_role != user.role or not next_active):
            return Response({"detail": "Use another administrator to change your role or deactivate your account."}, status=400)
        if user.role == CustomUser.Role.ADMIN and (next_role != user.role or not next_active):
            if not any(actor.pk != user.pk and actor.is_active and actor.is_staff for actor in admins):
                return Response({"detail": "At least one active administrator must remain."}, status=400)
        user = serializer.save()
        audit(
            request,
            "ADMIN_USER_UPDATE",
            "USER",
            user.id,
            changes=edit_changes(before, user),
        )
        return Response(UserSerializer(user).data)
