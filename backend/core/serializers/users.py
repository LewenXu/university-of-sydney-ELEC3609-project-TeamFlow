"""Users serializers for the league application."""

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from rest_framework import serializers

from core.auth_utils import MAX_LEGACY_MANAGER_ID
from core.models import CustomUser, ManagerProfile, Team
from core.serializers.fields import EnumNameField, NormalizedUsernameField


def _check_account_available(
    data,
    *,
    instance_id=None,
    legacy_manager_id=None,
):
    """Report account values that another request has already stored.

    Field validators run before the write transaction starts, so a competing
    request can occupy a unique value in between. This runs again inside the
    transaction and, after a failed write has rolled back, so a lost race is
    reported as a field error instead of an unhandled IntegrityError.
    """
    errors = {}

    if "username" in data:
        queryset = CustomUser.objects.filter(
            username__iexact=data["username"],
        )

        if instance_id is not None:
            queryset = queryset.exclude(pk=instance_id)

        if queryset.exists():
            errors["username"] = [
                "A user with this username already exists.",
            ]

    if "email" in data:
        queryset = CustomUser.objects.filter(
            email__iexact=data["email"],
        )

        if instance_id is not None:
            queryset = queryset.exclude(pk=instance_id)

        if queryset.exists():
            errors["email"] = [
                "A user with this email already exists.",
            ]

    if (
        legacy_manager_id is not None
        and ManagerProfile.objects.filter(
            legacy_manager_id=legacy_manager_id,
        ).exists()
    ):
        errors["legacy_manager_id"] = [
            "A manager with this ID already exists.",
        ]

    if errors:
        raise serializers.ValidationError(errors)


class UserSerializer(serializers.ModelSerializer):
    username = NormalizedUsernameField()
    display_name = serializers.CharField(read_only=True)
    legacy_manager_id = serializers.SerializerMethodField()
    role = EnumNameField(CustomUser.Role, read_only=True)

    class Meta:
        model = CustomUser
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "display_name",
            "phone_number",
            "avatar_color",
            "role",
            "is_staff",
            "is_active",
            "date_joined",
            "last_login",
            "legacy_manager_id",
        ]
        read_only_fields = [
            "id",
            "role",
            "is_staff",
            "is_active",
            "date_joined",
            "last_login",
        ]

    def get_legacy_manager_id(self, obj):
        profile = getattr(obj, "manager_profile", None)
        return profile.legacy_manager_id if profile else None

    def validate_email(self, value):
        value = value.strip().lower()
        queryset = CustomUser.objects.filter(email__iexact=value)

        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return value

    def update(self, instance, validated_data):
        instance_id = instance.pk

        try:
            with transaction.atomic():
                locked = CustomUser.objects.select_for_update().get(
                    pk=instance_id,
                )

                _check_account_available(
                    validated_data,
                    instance_id=instance_id,
                )

                return super().update(locked, validated_data)

        except IntegrityError:
            _check_account_available(
                validated_data,
                instance_id=instance_id,
            )
            raise


class RegisterSerializer(serializers.ModelSerializer):
    username = NormalizedUsernameField()
    first_name = serializers.CharField(max_length=150, allow_blank=False)
    last_name = serializers.CharField(max_length=150, allow_blank=False)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    class Meta:
        model = CustomUser
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "password_confirm",
        ]

    def validate_email(self, value):
        value = value.strip().lower()

        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match.",
            })

        candidate = CustomUser(**{
            name: attrs.get(name, "")
            for name in ("username", "email", "first_name", "last_name")
        })

        validate_password(attrs["password"], user=candidate)

        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                _check_account_available(validated_data)

                return CustomUser.objects.create_user(
                    role=CustomUser.Role.USER,
                    **validated_data,
                )

        except IntegrityError:
            _check_account_available(validated_data)
            raise


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    role = EnumNameField(CustomUser.Role, required=False)
    legacy_manager_id = serializers.IntegerField(
        write_only=True, required=False, min_value=1,
        max_value=MAX_LEGACY_MANAGER_ID,
    )

    class Meta:
        model = CustomUser
        fields = [
            "first_name", "last_name", "phone_number", "avatar_color",
            "is_active", "role", "legacy_manager_id",
        ]

    def validate(self, attrs):
        role = attrs.get("role", self.instance.role)
        if role not in CustomUser.Role.values:
            raise serializers.ValidationError({"role": "Choose Supporter, Manager or Administrator."})
        manager_id = attrs.get("legacy_manager_id")
        if role != CustomUser.Role.MANAGER and manager_id is not None:
            raise serializers.ValidationError({
                "legacy_manager_id": "Only managers can have a manager ID.",
            })
        if role == CustomUser.Role.MANAGER:
            profile = ManagerProfile.objects.filter(user_id=self.instance.pk).first()
            if profile:
                if manager_id is not None and manager_id != profile.legacy_manager_id:
                    raise serializers.ValidationError({
                        "legacy_manager_id": "An existing manager ID cannot be changed here.",
                    })
            elif manager_id is None:
                raise serializers.ValidationError({
                    "legacy_manager_id": "A manager ID is required when switching to Manager.",
                })
            elif ManagerProfile.objects.filter(legacy_manager_id=manager_id).exists():
                raise serializers.ValidationError({
                    "legacy_manager_id": "A manager with this ID already exists.",
                })
        return attrs

    def update(self, instance, validated_data):
        data = dict(validated_data)
        manager_id = data.pop("legacy_manager_id", None)
        try:
            with transaction.atomic():
                user = CustomUser.objects.select_for_update().get(pk=instance.pk)
                # Revalidate the current role/profile after obtaining the user lock.
                self.instance = user
                self.validate(validated_data)
                next_role = data.get("role", user.role)
                changed = next_role != user.role
                if changed and next_role != CustomUser.Role.MANAGER:
                    profile = ManagerProfile.objects.filter(user_id=user.pk).first()
                    if profile:
                        if profile.team_id:
                            Team.objects.select_for_update().get(pk=profile.team_id)
                        ManagerProfile.objects.select_for_update().get(pk=profile.pk).delete()
                if changed:
                    data["is_staff"] = next_role == CustomUser.Role.ADMIN
                user = super().update(user, data)
                if changed and next_role == CustomUser.Role.MANAGER:
                    ManagerProfile.objects.create(user=user, legacy_manager_id=manager_id)
                if changed:
                    from core.auth_utils import revoke_user_sessions
                    revoke_user_sessions(user)
                return user
        except IntegrityError:
            if manager_id is not None and ManagerProfile.objects.filter(
                legacy_manager_id=manager_id,
            ).exists():
                raise serializers.ValidationError({
                    "legacy_manager_id": "A manager with this ID already exists.",
                })
            raise


class AdminUserCreateSerializer(serializers.ModelSerializer):
    username = NormalizedUsernameField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    legacy_manager_id = serializers.IntegerField(
        write_only=True,
        required=False,
        min_value=1,
        # Same ceiling as the login lookup and the integer column, so an
        # out-of-range ID is a field error rather than a database overflow.
        max_value=MAX_LEGACY_MANAGER_ID,
    )
    role = EnumNameField(
        CustomUser.Role,
        required=False,
        default=CustomUser.Role.USER,
    )

    class Meta:
        model = CustomUser
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "avatar_color",
            "role",
            "is_active",
            "password",
            "password_confirm",
            "legacy_manager_id",
        ]

    def validate_email(self, value):
        value = value.strip().lower()

        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return value

    def validate_legacy_manager_id(self, value):
        if ManagerProfile.objects.filter(legacy_manager_id=value).exists():
            raise serializers.ValidationError(
                "A manager with this ID already exists."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({
                "password_confirm": "Passwords do not match.",
            })

        candidate = CustomUser(**{
            name: attrs.get(name, "")
            for name in ("username", "email", "first_name", "last_name")
        })

        validate_password(attrs["password"], user=candidate)

        role = attrs.get("role", CustomUser.Role.USER)

        if role == CustomUser.Role.ADMIN:
            raise serializers.ValidationError({
                "role": (
                    "Create the account first, then use Edit account "
                    "to grant Administrator access."
                ),
            })

        legacy_manager_id = attrs.get("legacy_manager_id")

        if role == CustomUser.Role.MANAGER and not legacy_manager_id:
            raise serializers.ValidationError({
                "legacy_manager_id": "A manager ID is required.",
            })

        if role != CustomUser.Role.MANAGER and legacy_manager_id:
            raise serializers.ValidationError({
                "legacy_manager_id": "Only managers can have a manager ID.",
            })

        return attrs

    def create(self, validated_data):
        data = dict(validated_data)
        legacy_manager_id = data.pop("legacy_manager_id", None)
        role = data.get("role", CustomUser.Role.USER)
        password = data.pop("password")

        try:
            with transaction.atomic():
                _check_account_available(
                    data,
                    legacy_manager_id=legacy_manager_id,
                )

                user = CustomUser.objects.create_user(
                    password=password,
                    is_staff=role == CustomUser.Role.ADMIN,
                    is_superuser=False,
                    **data,
                )

                if role == CustomUser.Role.MANAGER:
                    ManagerProfile.objects.create(
                        user=user,
                        legacy_manager_id=legacy_manager_id,
                    )

                return user

        except IntegrityError:
            # The account and manager profile share this transaction, so a
            # lost race has already rolled back both before it is inspected.
            _check_account_available(
                data,
                legacy_manager_id=legacy_manager_id,
            )
            raise
