"""Account lifecycle rules shared by administrator write adapters."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.auth_utils import revoke_user_sessions
from core.models import CustomUser, ManagerProfile, Team


class AccountService:
    @staticmethod
    def validate_update(user, attrs):
        role = attrs.get("role", user.role)
        if role not in CustomUser.Role.values:
            raise ValidationError({"role": "Choose Supporter, Manager or Administrator."})
        manager_id = attrs.get("legacy_manager_id")
        if role != CustomUser.Role.MANAGER and manager_id is not None:
            raise ValidationError({
                "legacy_manager_id": "Only managers can have a manager ID.",
            })
        if role == CustomUser.Role.MANAGER:
            profile = ManagerProfile.objects.filter(user_id=user.pk).first()
            if profile:
                if manager_id is not None and manager_id != profile.legacy_manager_id:
                    raise ValidationError({
                        "legacy_manager_id": "An existing manager ID cannot be changed here.",
                    })
            elif manager_id is None:
                raise ValidationError({
                    "legacy_manager_id": "A manager ID is required when switching to Manager.",
                })
            elif ManagerProfile.objects.filter(legacy_manager_id=manager_id).exists():
                raise ValidationError({
                    "legacy_manager_id": "A manager with this ID already exists.",
                })
        return attrs

    @staticmethod
    def update_account(user_id, validated_data):
        allowed = {'first_name', 'last_name', 'phone_number', 'avatar_color',
                   'is_active', 'role', 'legacy_manager_id'}
        if set(validated_data) - allowed:
            raise ValidationError('This account field cannot be changed here.')
        data = dict(validated_data)
        manager_id = data.pop('legacy_manager_id', None)
        try:
            with transaction.atomic():
                user = CustomUser.objects.select_for_update().get(pk=user_id)
                # Recheck against locked state: pre-save validation can become stale.
                AccountService.validate_update(user, validated_data)
                next_role = data.get('role', user.role)
                changed = next_role != user.role
                if changed and next_role != CustomUser.Role.MANAGER:
                    profile = ManagerProfile.objects.filter(user_id=user.pk).first()
                    if profile:
                        if profile.team_id:
                            Team.objects.select_for_update().get(pk=profile.team_id)
                        ManagerProfile.objects.select_for_update().get(pk=profile.pk).delete()
                if changed:
                    data['is_staff'] = next_role == CustomUser.Role.ADMIN
                for field, value in data.items():
                    setattr(user, field, value)
                user.save()
                if changed and next_role == CustomUser.Role.MANAGER:
                    ManagerProfile.objects.create(user=user, legacy_manager_id=manager_id)
                if changed:
                    revoke_user_sessions(user)
                return user
        except IntegrityError:
            # The savepoint has rolled back before checking a rival manager ID.
            if manager_id is not None and ManagerProfile.objects.filter(
                legacy_manager_id=manager_id,
            ).exists():
                raise ValidationError({
                    'legacy_manager_id': 'A manager with this ID already exists.',
                })
            raise
