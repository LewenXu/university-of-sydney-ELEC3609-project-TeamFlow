from rest_framework.permissions import BasePermission

from .models import CustomUser


class IsSupporter(BasePermission):
    message = "An active supporter account is required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active and request.user.role == CustomUser.Role.USER)


class IsManager(BasePermission):
    message = "A team-manager account is required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role == CustomUser.Role.MANAGER
            and hasattr(request.user, "manager_profile")
        )


class IsPlatformAdmin(BasePermission):
    message = "An active platform-administrator account is required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.is_staff
            and request.user.role == CustomUser.Role.ADMIN
        )
