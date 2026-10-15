from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models, transaction
from django.db.models import Q
from django.db.models.signals import pre_delete
from django.db.models.deletion import ProtectedError
from django.dispatch import receiver
from django.utils import timezone


class CustomUser(AbstractUser):
    class Role(models.IntegerChoices):
        USER = 1, "Supporter"
        MANAGER = 2, "Team manager"
        ADMIN = 3, "Administrator"

    email = models.EmailField(unique=True)
    role = models.SmallIntegerField(choices=Role.choices, default=Role.USER, db_index=True)
    phone_number = models.CharField(max_length=24, blank=True)
    avatar_color = models.CharField(
        max_length=7,
        default="#3b82f6",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a six-digit hex colour.")],
    )
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    favourite_teams = models.ManyToManyField(
        "Team",
        through="Favourite",
        related_name="followers",
        blank=True,
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta(AbstractUser.Meta):
        constraints = [models.CheckConstraint(condition=Q(role__in=[1, 2, 3]), name="user_role_domain")]

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_staff = True
        if self.pk and self.role != self.Role.MANAGER and ManagerProfile.objects.filter(user_id=self.pk).exists():
            raise ValidationError("A manager profile must be removed before changing its account role.")
        deactivating = self.pk and not self.is_active and type(self).objects.filter(pk=self.pk, is_active=True).exists()
        super().save(*args, **kwargs)
        if deactivating:
            from .auth_utils import revoke_user_sessions
            revoke_user_sessions(self)

    @property
    def display_name(self):
        return self.get_full_name().strip() or self.username


class TeamQuerySet(models.QuerySet):
    @transaction.atomic
    def update(self, **kwargs):
        # Bulk status changes have the same appointment lifecycle as model.save().
        if "status" in kwargs and kwargs["status"] != Team.Status.ACTIVE:
            ManagerProfile.objects.filter(team_id__in=self.values("pk")).update(team=None, appointed_at=None)
        return super().update(**kwargs)


class Team(models.Model):
    class Status(models.IntegerChoices):
        ACTIVE = 1, "Active"
        INACTIVE = 2, "Inactive"
        ARCHIVED = 3, "Archived"

    objects = TeamQuerySet.as_manager()

    local_name = models.CharField(max_length=80)
    team_name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=180, unique=True)
    description = models.TextField(blank=True)
    accent_color = models.CharField(
        max_length=7,
        default="#2563eb",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a six-digit hex colour.")],
    )
    status = models.SmallIntegerField(choices=Status.choices, default=Status.ACTIVE, db_index=True)
    founded_year = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1800), MaxValueValidator(2100)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["local_name", "team_name"]
        constraints = [
            models.UniqueConstraint(fields=["local_name", "team_name"], name="unique_team_identity"),
            models.CheckConstraint(condition=Q(status__in=[1, 2, 3]), name="team_status_domain"),
            models.CheckConstraint(condition=Q(founded_year__isnull=True) | Q(founded_year__range=(1800, 2100)), name="team_founded_year_range"),
        ]

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.pk:
            type(self).objects.select_for_update().filter(pk=self.pk).exists()
        super().save(*args, **kwargs)
        if type(self).objects.filter(pk=self.pk).exclude(status=self.Status.ACTIVE).exists():
            ManagerProfile.objects.filter(team_id=self.pk).update(team=None, appointed_at=None)

    def __str__(self):
        return f"{self.local_name} {self.team_name}"


class ManagerProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="manager_profile")
    legacy_manager_id = models.PositiveIntegerField(unique=True, db_index=True)
    team = models.OneToOneField(
        Team,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="manager_profile",
    )
    appointed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["legacy_manager_id"]
        constraints = [models.CheckConstraint(condition=(Q(team__isnull=True, appointed_at__isnull=True) | Q(team__isnull=False, appointed_at__isnull=False)), name="manager_appointment_pair")]

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.user_id and self.user.role != CustomUser.Role.MANAGER:
            raise ValidationError("Only manager accounts can have a manager profile.")
        previous = type(self).objects.filter(pk=self.pk).values("team_id", "appointed_at").first() if self.pk else None
        if self.team_id is None:
            self.appointed_at = None
        elif not previous or previous["team_id"] != self.team_id or not self.appointed_at:
            self.appointed_at = timezone.now()
        if kwargs.get("update_fields") is not None and "team" in kwargs["update_fields"]:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"appointed_at"}
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.display_name} (#{self.legacy_manager_id})"


class PositionType(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)
    label = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=Q(id=1, label="Fullback") | Q(id=2, label="Wing") | Q(id=3, label="Centre") | Q(id=4, label="Halfback") | Q(id=5, label="Forward"), name="position_type_fixed_values")]

    def __str__(self):
        return self.label


class PlayerStatus(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)
    label = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=Q(id=1, label="Active") | Q(id=2, label="Injured") | Q(id=3, label="Suspended") | Q(id=4, label="Released"), name="player_status_fixed_values")]

    def __str__(self):
        return self.label


class PlayerQuerySet(models.QuerySet):
    @transaction.atomic
    def update(self, **kwargs):
        # Cross-row slot compatibility cannot be represented by a SQL CHECK.
        if any(key in kwargs for key in ("status", "status_id", "team", "team_id")):
            affected = list(self.values_list("pk", flat=True))
            result = super().update(**kwargs)
            ActiveSlot.objects.filter(player_id__in=affected).exclude(player__status_id=Player.Status.ACTIVE, team_id=models.F("player__team_id")).delete()
            return result
        return super().update(**kwargs)


class Player(models.Model):
    class Position(models.IntegerChoices):
        FULLBACK = 1, "Fullback"
        WING = 2, "Wing"
        CENTRE = 3, "Centre"
        HALFBACK = 4, "Halfback"
        FORWARD = 5, "Forward"

    class Status(models.IntegerChoices):
        ACTIVE = 1, "Active"
        INJURED = 2, "Injured"
        SUSPENDED = 3, "Suspended"
        RELEASED = 4, "Released"

    objects = PlayerQuerySet.as_manager()

    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    position = models.ForeignKey(PositionType, on_delete=models.PROTECT, related_name="players")
    jersey_number = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
    )
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="players")
    status = models.ForeignKey(PlayerStatus, on_delete=models.PROTECT, default=Status.ACTIVE, related_name="players")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["last_name", "first_name"]
        indexes = [models.Index(fields=["team", "status"], name="core_player_team_id_4d8ae5_idx")]
        constraints = [models.CheckConstraint(condition=Q(jersey_number__isnull=True) | Q(jersey_number__range=(1, 99)), name="player_jersey_range")]

    def __init__(self, *args, **kwargs):
        # Integer IDs are convenient for scripts; the model still uses real FKs.
        for field in ("position", "status"):
            if field in kwargs and isinstance(kwargs[field], int):
                kwargs[f"{field}_id"] = kwargs.pop(field)
        super().__init__(*args, **kwargs)

    @property
    def joined_at(self):
        return self.created_at

    @transaction.atomic
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        ActiveSlot.objects.filter(player_id=self.pk).exclude(team_id=models.F("player__team_id"), player__status_id=self.Status.ACTIVE).delete()

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class ActiveSlot(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="active_slots")
    slot_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    player = models.OneToOneField(Player, on_delete=models.CASCADE, related_name="active_slot")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["slot_number"]
        constraints = [
            models.UniqueConstraint(fields=["team", "slot_number"], name="unique_team_active_slot"),
            models.CheckConstraint(condition=Q(slot_number__range=(1, 5)), name="active_slot_number_range"),
        ]

    def clean(self):
        if self.player_id and self.team_id and self.player.team_id != self.team_id:
            raise ValidationError("The active player must belong to the same team.")
        if self.player_id and self.player.status_id != Player.Status.ACTIVE:
            raise ValidationError("Only active players can enter the active lineup.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.team} · slot {self.slot_number} · {self.player}"


@receiver(pre_delete, sender=Team)
def clear_deleted_team_appointments(sender, instance, using, **kwargs):
    # Runs for both instance.delete() and QuerySet.delete(), before SET_NULL.
    ManagerProfile.objects.using(using).filter(team_id=instance.pk).update(team=None, appointed_at=None)


@receiver(pre_delete, sender=PositionType)
@receiver(pre_delete, sender=PlayerStatus)
def protect_reference_values(sender, instance, **kwargs):
    raise ProtectedError("The fixed league reference values cannot be deleted.", [instance])


class Favourite(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="favourites")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="favourited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "team"], name="unique_user_favourite")]


class Announcement(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    title = models.CharField(max_length=160)
    body = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    author = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name="announcements")
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return self.title


class AuditLog(models.Model):
    actor = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name="audit_events")
    action = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=60, db_index=True)
    entity_id = models.CharField(max_length=80, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        actor = self.actor.display_name if self.actor else "System"
        return f"{actor}: {self.action} {self.entity_type} {self.entity_id}".strip()


class ExternalApiSnapshot(models.Model):
    """Persisted cache for optional third-party enhancements.

    External data is deliberately isolated from the core league tables so a
    provider outage can never prevent roster, authentication, or admin work.
    """

    provider = models.CharField(max_length=40, db_index=True)
    cache_key = models.CharField(max_length=120)
    payload = models.JSONField(default=dict)
    expires_at = models.DateTimeField(db_index=True)
    last_error = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["provider", "cache_key"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "cache_key"],
                name="unique_external_api_snapshot",
            )
        ]

    def __str__(self):
        return f"{self.provider}:{self.cache_key}"

class ExternalApiRefreshLease(models.Model):
    """Shared, expiring ownership of an external API cache refresh."""

    provider = models.CharField(max_length=40)
    cache_key = models.CharField(max_length=120)
    owner = models.CharField(max_length=32, blank=True, default="")
    expires_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "cache_key"],
                name="unique_external_api_refresh_lease",
            )
        ]