from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from collections.abc import Mapping

from .auth_utils import (
    LOGIN_IDENTIFIER_MAX_LENGTH,
    LOGIN_PASSWORD_MAX_LENGTH,
    MAX_LEGACY_MANAGER_ID,
)
from .models import (
    ActiveSlot,
    Announcement,
    AuditLog,
    CustomUser,
    Favourite,
    ManagerProfile,
    Player,
    Team,
)

MAX_DATABASE_ID = (1 << 63) - 1


def parse_positive_integer(value, *, field_name, maximum=MAX_DATABASE_ID):
    """Accept bounded positive integers and ASCII decimal strings."""
    message = f"Enter an integer between 1 and {maximum}."

    if isinstance(value, bool):
        raise serializers.ValidationError({field_name: [message]})

    if isinstance(value, int):
        number = value
    elif (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and value.isascii()
        and value.isdecimal()
    ):
        number = int(value)
    else:
        raise serializers.ValidationError({field_name: [message]})

    if not 1 <= number <= maximum:
        raise serializers.ValidationError({field_name: [message]})

    return number

class ObjectRequestSerializer(serializers.Serializer):
    """Validate an object body without discarding its existing fields."""

    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise serializers.ValidationError({
                "non_field_errors": [
                    "Request body must be a JSON object.",
                ],
            })

        return data


def validate_object_payload(data):
    serializer = ObjectRequestSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data

class StrictLoginStringField(serializers.CharField):
    """Reject non-string credentials instead of coercing JSON numbers."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")

        if self.max_length is not None and len(data) > self.max_length:
            self.fail("max_length", max_length=self.max_length)

        return super().to_internal_value(data)


class LoginSerializer(serializers.Serializer):
    identifier = StrictLoginStringField(
        max_length=LOGIN_IDENTIFIER_MAX_LENGTH,
        allow_blank=False,
        trim_whitespace=True,
    )
    password = StrictLoginStringField(
        max_length=LOGIN_PASSWORD_MAX_LENGTH,
        allow_blank=False,
        trim_whitespace=False,
        write_only=True,
    )


class EnumNameField(serializers.Field):
    """Keep readable REST values while persisting the SRS integer codes."""

    def __init__(self, enum, *, use_label=False, **kwargs):
        self.enum = enum
        self.use_label = use_label
        super().__init__(**kwargs)

    def to_representation(self, value):
        choice = self.enum(value)
        return choice.label if self.use_label else choice.name

    def to_internal_value(self, value):
        if isinstance(value, bool):
            raise serializers.ValidationError("Select a valid option.")

        for choice in self.enum:
            symbol = choice.label if self.use_label else choice.name

            if value == symbol or (
                isinstance(value, int) and value == choice.value
            ):
                return choice.value

        raise serializers.ValidationError("Select a valid option.")


class NormalizedUsernameField(serializers.CharField):
    """Validate the canonical username that will actually be stored."""

    def __init__(self, **kwargs):
        super().__init__(
            max_length=150,
            allow_blank=False,
            trim_whitespace=True,
            validators=[
                UnicodeUsernameValidator(),
                UniqueValidator(
                    queryset=CustomUser.objects.all(),
                    lookup="iexact",
                    message="A user with this username already exists.",
                ),
            ],
            **kwargs,
        )

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")

        if len(data) > self.max_length:
            self.fail("max_length", max_length=self.max_length)

        normalized = CustomUser.normalize_username(data).strip()

        return super().to_internal_value(normalized)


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


class PlayerSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    team_name = serializers.SerializerMethodField()
    active_slot = serializers.SerializerMethodField()
    position = EnumNameField(
        Player.Position,
        use_label=True,
        source="position_id",
    )
    status = EnumNameField(
        Player.Status,
        source="status_id",
        read_only=True,
    )
    joined_at = serializers.DateTimeField(
        source="created_at",
        read_only=True,
    )

    class Meta:
        model = Player
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "position",
            "jersey_number",
            "team",
            "team_name",
            "status",
            "active_slot",
            "created_at",
            "joined_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "team",
            "team_name",
            "active_slot",
            "created_at",
            "joined_at",
            "updated_at",
        ]

    def get_full_name(self, obj):
        return str(obj)

    def get_team_name(self, obj):
        return str(obj.team) if obj.team else None

    def get_active_slot(self, obj):
        slot = getattr(obj, "active_slot", None)
        return slot.slot_number if slot else None


class ActiveSlotSerializer(serializers.ModelSerializer):
    player = PlayerSerializer(read_only=True)

    class Meta:
        model = ActiveSlot
        fields = ["slot_number", "player", "updated_at"]


class TeamSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    manager = serializers.SerializerMethodField()
    player_count = serializers.SerializerMethodField()
    active_count = serializers.SerializerMethodField()
    is_favourite = serializers.SerializerMethodField()
    status = EnumNameField(Team.Status, read_only=True)

    class Meta:
        model = Team
        fields = [
            "id",
            "local_name",
            "team_name",
            "display_name",
            "slug",
            "description",
            "accent_color",
            "status",
            "founded_year",
            "manager",
            "player_count",
            "active_count",
            "is_favourite",
            "created_at",
            "updated_at",
        ]

    def get_display_name(self, obj):
        return str(obj)

    def get_manager(self, obj):
        profile = getattr(obj, "manager_profile", None)

        if not profile:
            return None

        return {
            "id": profile.id,
            "legacy_manager_id": profile.legacy_manager_id,
            "name": profile.user.display_name,
        }

    def get_player_count(self, obj):
        annotated = getattr(obj, "player_count", None)
        return annotated if annotated is not None else obj.players.count()

    def get_active_count(self, obj):
        annotated = getattr(obj, "active_count", None)

        return (
            annotated
            if annotated is not None
            else obj.active_slots.count()
        )

    def get_is_favourite(self, obj):
        request = self.context.get("request")

        if not request or not request.user.is_authenticated:
            return False

        prefetched = getattr(obj, "viewer_favourites", None)

        if prefetched is not None:
            return bool(prefetched)

        return Favourite.objects.filter(
            user=request.user,
            team=obj,
        ).exists()


class TeamDetailSerializer(TeamSerializer):
    players = PlayerSerializer(many=True, read_only=True)
    active_slots = ActiveSlotSerializer(many=True, read_only=True)

    class Meta(TeamSerializer.Meta):
        fields = TeamSerializer.Meta.fields + ["players", "active_slots"]


class TeamWriteSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(
        required=False,
        allow_blank=True,
        max_length=180,
        validators=[
            UniqueValidator(
                queryset=Team.objects.all(),
                message="A team with this slug already exists.",
            )
        ],
    )
    status = EnumNameField(Team.Status, required=True)
    accent_color = serializers.RegexField(
        r"^#[0-9A-Fa-f]{6}$",
        max_length=7,
        required=True,
    )

    class Meta:
        model = Team
        fields = [
            "local_name",
            "team_name",
            "slug",
            "description",
            "accent_color",
            "status",
            "founded_year",
        ]

    def validate(self, attrs):
        if (
            (not self.instance and not attrs.get("slug"))
            or ("slug" in attrs and not attrs["slug"])
        ):
            local_name = attrs.get(
                "local_name",
                getattr(self.instance, "local_name", ""),
            )
            team_name = attrs.get(
                "team_name",
                getattr(self.instance, "team_name", ""),
            )

            base = (slugify(f"{local_name}-{team_name}") or "team")[:170]
            candidate = base
            suffix = 2

            existing = Team.objects.all()

            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)

            while existing.filter(slug=candidate).exists():
                candidate = f"{base}-{suffix}"
                suffix += 1

            attrs["slug"] = candidate

        return attrs

    @staticmethod
    def _attempted_values(source, validated_data):
        """Unique values this write would store, falling back to the row."""
        return {
            "slug": validated_data.get("slug", source.slug),
            "local_name": validated_data.get(
                "local_name",
                source.local_name,
            ),
            "team_name": validated_data.get(
                "team_name",
                source.team_name,
            ),
        }

    @staticmethod
    def _raise_conflicts(
        *,
        slug,
        local_name,
        team_name,
        instance_id=None,
    ):
        """Report unique team values another request has already stored.

        Covers the slug and the ``unique_team_identity`` constraint on the
        local name / team name pair.
        """
        existing = Team.objects.all()

        if instance_id is not None:
            existing = existing.exclude(pk=instance_id)

        errors = {}

        if existing.filter(slug=slug).exists():
            errors["slug"] = ["A team with this slug already exists."]

        if existing.filter(
            local_name=local_name,
            team_name=team_name,
        ).exists():
            errors["non_field_errors"] = [
                "The fields local_name, team_name must make a unique set.",
            ]

        if errors:
            raise serializers.ValidationError(errors)

    def create(self, validated_data):
        # A blank, unsaved Team supplies the model defaults for any value
        # the payload omits.
        attempted = self._attempted_values(Team(), validated_data)

        try:
            with transaction.atomic():
                self._raise_conflicts(**attempted)

                return super().create(validated_data)

        except IntegrityError:
            # Inspect conflicts only after the failed write has rolled back.
            self._raise_conflicts(**attempted)
            raise

    def update(self, instance, validated_data):
        instance_id = instance.pk
        attempted = self._attempted_values(instance, validated_data)

        try:
            with transaction.atomic():
                locked = Team.objects.select_for_update().get(
                    pk=instance_id,
                )

                attempted = self._attempted_values(locked, validated_data)
                self._raise_conflicts(
                    **attempted,
                    instance_id=instance_id,
                )

                return super().update(locked, validated_data)

        except IntegrityError:
            # Rollback also preserves manager appointment changes.
            self._raise_conflicts(
                **attempted,
                instance_id=instance_id,
            )
            raise


class AdminPlayerWriteSerializer(serializers.ModelSerializer):
    position = EnumNameField(
        Player.Position,
        use_label=True,
        source="position_id",
    )
    status = EnumNameField(
        Player.Status,
        source="status_id",
        required=False,
        default=Player.Status.ACTIVE,
    )

    class Meta:
        model = Player
        fields = [
            "first_name",
            "last_name",
            "position",
            "jersey_number",
            "team",
            "status",
        ]

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = Player.objects.select_for_update().get(pk=instance.pk)
        return super().update(instance, validated_data)


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            "first_name",
            "last_name",
            "phone_number",
            "avatar_color",
            "is_active",
        ]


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
                    "Administrators must be provisioned through the "
                    "trusted management command, not the web panel."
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


class AnnouncementWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["title", "body", "status"]


class ManagerSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    team = TeamSerializer(read_only=True)

    class Meta:
        model = ManagerProfile
        fields = [
            "id",
            "legacy_manager_id",
            "user",
            "team",
            "appointed_at",
        ]


class AnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "body",
            "status",
            "author",
            "author_name",
            "created_at",
            "published_at",
        ]
        read_only_fields = ["author", "created_at", "published_at"]

    def get_author_name(self, obj):
        return obj.author.display_name if obj.author else "TeamFlow"


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_name",
            "action",
            "entity_type",
            "entity_id",
            "details",
            "ip_address",
            "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.display_name if obj.actor else "System"