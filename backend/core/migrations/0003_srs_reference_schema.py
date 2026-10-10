"""Preserve existing league rows while adopting the Assignment 1 schema."""

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models
from django.utils import timezone


POSITIONS = [(1, "Fullback"), (2, "Wing"), (3, "Centre"), (4, "Halfback"), (5, "Forward")]
STATUSES = [(1, "Active"), (2, "Injured"), (3, "Suspended"), (4, "Released")]


def convert_existing_rows(apps, schema_editor):
    alias = schema_editor.connection.alias
    Position = apps.get_model("core", "PositionType")
    Status = apps.get_model("core", "PlayerStatus")
    User = apps.get_model("core", "CustomUser")
    Team = apps.get_model("core", "Team")
    Player = apps.get_model("core", "Player")
    Manager = apps.get_model("core", "ManagerProfile")
    Slot = apps.get_model("core", "ActiveSlot")
    for pk, label in POSITIONS:
        Position.objects.using(alias).update_or_create(pk=pk, defaults={"label": label})
    for pk, label in STATUSES:
        Status.objects.using(alias).update_or_create(pk=pk, defaults={"label": label})
    role_map = {"USER": 1, "MANAGER": 2, "ADMIN": 3}
    team_map = {"ACTIVE": 1, "INACTIVE": 2, "ARCHIVED": 3}
    position_map = {label: pk for pk, label in POSITIONS}
    status_map = {label.upper(): pk for pk, label in STATUSES}
    for user in User.objects.using(alias).all().iterator():
        if user.legacy_role not in role_map:
            raise ValueError(f"Cannot migrate unknown user role on user {user.pk}.")
        User.objects.using(alias).filter(pk=user.pk).update(role=role_map[user.legacy_role])
    for team in Team.objects.using(alias).all().iterator():
        if team.legacy_status not in team_map:
            raise ValueError(f"Cannot migrate unknown team status on team {team.pk}.")
        if team.founded_year is not None and not 1800 <= team.founded_year <= 2100:
            raise ValueError(f"Team {team.pk} has an invalid founded year; correct it before migration.")
        Team.objects.using(alias).filter(pk=team.pk).update(status=team_map[team.legacy_status])
    for player in Player.objects.using(alias).all().iterator():
        if player.legacy_position not in position_map or player.legacy_status not in status_map:
            raise ValueError(f"Cannot migrate unknown player reference value on player {player.pk}.")
        if player.jersey_number is not None and not 1 <= player.jersey_number <= 99:
            raise ValueError(f"Player {player.pk} has an invalid jersey; correct it before migration.")
        Player.objects.using(alias).filter(pk=player.pk).update(position_id=position_map[player.legacy_position], status_id=status_map[player.legacy_status])
    for manager in Manager.objects.using(alias).select_related("user", "team").iterator():
        if manager.user.role != 2:
            raise ValueError(f"Manager profile {manager.pk} belongs to a non-manager account; correct it before migration.")
        if manager.team_id and manager.team.status == 1:
            Manager.objects.using(alias).filter(pk=manager.pk).update(appointed_at=manager.appointed_at or timezone.now())
        else:
            Manager.objects.using(alias).filter(pk=manager.pk).update(team_id=None, appointed_at=None)
    if User.objects.using(alias).filter(role=2, manager_profile__isnull=True).exists():
        raise ValueError("A manager account has no profile; add its explicit legacy manager ID before migration.")
    # Remove only invalid derived lineup relationships, never player records.
    for slot in Slot.objects.using(alias).select_related("player").iterator():
        if not 1 <= slot.slot_number <= 5 or slot.player.status_id != 1 or slot.player.team_id != slot.team_id:
            Slot.objects.using(alias).filter(pk=slot.pk).delete()


def restore_string_values(apps, schema_editor):
    alias = schema_editor.connection.alias
    User = apps.get_model("core", "CustomUser")
    Team = apps.get_model("core", "Team")
    Player = apps.get_model("core", "Player")
    Manager = apps.get_model("core", "ManagerProfile")
    for pk, label in ((1, "USER"), (2, "MANAGER"), (3, "ADMIN")):
        User.objects.using(alias).filter(role=pk).update(legacy_role=label)
    for pk, label in ((1, "ACTIVE"), (2, "INACTIVE"), (3, "ARCHIVED")):
        Team.objects.using(alias).filter(status=pk).update(legacy_status=label)
    for pk, label in POSITIONS:
        Player.objects.using(alias).filter(position_id=pk).update(legacy_position=label)
    for pk, label in STATUSES:
        Player.objects.using(alias).filter(status_id=pk).update(legacy_status=label.upper())
    # The old schema treated this as a non-null profile creation timestamp.
    # Its exact discarded value for an unassigned profile is not recoverable;
    # backfill only those null values before restoring the legacy NOT NULL.
    Manager.objects.using(alias).filter(appointed_at__isnull=True).update(appointed_at=timezone.now())


class Migration(migrations.Migration):
    dependencies = [("core", "0002_external_weather_snapshot")]
    operations = [
        migrations.CreateModel(name="PositionType", fields=[("id", models.PositiveSmallIntegerField(primary_key=True, serialize=False)), ("label", models.CharField(max_length=20, unique=True))], options={"ordering": ["id"]}),
        migrations.CreateModel(name="PlayerStatus", fields=[("id", models.PositiveSmallIntegerField(primary_key=True, serialize=False)), ("label", models.CharField(max_length=20, unique=True))], options={"ordering": ["id"]}),
        migrations.RemoveIndex(model_name="player", name="core_player_team_id_4d8ae5_idx"),
        migrations.RenameField(model_name="customuser", old_name="role", new_name="legacy_role"),
        migrations.RenameField(model_name="team", old_name="status", new_name="legacy_status"),
        migrations.RenameField(model_name="player", old_name="position", new_name="legacy_position"),
        migrations.RenameField(model_name="player", old_name="status", new_name="legacy_status"),
        migrations.RenameField(model_name="player", old_name="joined_at", new_name="created_at"),
        # Nullable staging columns can be recreated safely on reverse migration
        # before restore_string_values fills them with their symbolic values.
        migrations.AlterField(model_name="customuser", name="legacy_role", field=models.CharField(choices=[("USER", "Supporter"), ("MANAGER", "Team manager"), ("ADMIN", "Administrator")], db_index=True, default="USER", max_length=12, null=True)),
        migrations.AlterField(model_name="team", name="legacy_status", field=models.CharField(choices=[("ACTIVE", "Active"), ("INACTIVE", "Inactive"), ("ARCHIVED", "Archived")], db_index=True, default="ACTIVE", max_length=12, null=True)),
        migrations.AlterField(model_name="player", name="legacy_position", field=models.CharField(choices=[("Fullback", "Fullback"), ("Wing", "Wing"), ("Centre", "Centre"), ("Halfback", "Halfback"), ("Forward", "Forward")], max_length=20, null=True)),
        migrations.AlterField(model_name="player", name="legacy_status", field=models.CharField(choices=[("ACTIVE", "Active"), ("INJURED", "Injured"), ("SUSPENDED", "Suspended"), ("RELEASED", "Released")], db_index=True, default="ACTIVE", max_length=12, null=True)),
        migrations.AddField(model_name="customuser", name="role", field=models.SmallIntegerField(choices=[(1, "Supporter"), (2, "Team manager"), (3, "Administrator")], db_index=True, default=1)),
        migrations.AddField(model_name="team", name="status", field=models.SmallIntegerField(choices=[(1, "Active"), (2, "Inactive"), (3, "Archived")], db_index=True, default=1)),
        migrations.AddField(model_name="player", name="position", field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="players", to="core.positiontype")),
        migrations.AddField(model_name="player", name="status", field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="players", to="core.playerstatus")),
        migrations.AlterField(model_name="managerprofile", name="appointed_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.RunPython(convert_existing_rows, restore_string_values),
        migrations.RemoveField(model_name="customuser", name="legacy_role"),
        migrations.RemoveField(model_name="team", name="legacy_status"),
        migrations.RemoveField(model_name="player", name="legacy_position"),
        migrations.RemoveField(model_name="player", name="legacy_status"),
        migrations.AlterField(model_name="player", name="position", field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="players", to="core.positiontype")),
        migrations.AlterField(model_name="player", name="status", field=models.ForeignKey(default=1, on_delete=django.db.models.deletion.PROTECT, related_name="players", to="core.playerstatus")),
        migrations.AlterField(model_name="team", name="founded_year", field=models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(1800), django.core.validators.MaxValueValidator(2100)])),
        migrations.AddIndex(model_name="player", index=models.Index(fields=["team", "status"], name="core_player_team_id_4d8ae5_idx")),
        migrations.AddConstraint(model_name="customuser", constraint=models.CheckConstraint(condition=models.Q(role__in=[1, 2, 3]), name="user_role_domain")),
        migrations.AddConstraint(model_name="team", constraint=models.CheckConstraint(condition=models.Q(status__in=[1, 2, 3]), name="team_status_domain")),
        migrations.AddConstraint(model_name="team", constraint=models.CheckConstraint(condition=models.Q(founded_year__isnull=True) | models.Q(founded_year__range=(1800, 2100)), name="team_founded_year_range")),
        migrations.AddConstraint(model_name="managerprofile", constraint=models.CheckConstraint(condition=models.Q(team__isnull=True, appointed_at__isnull=True) | models.Q(team__isnull=False, appointed_at__isnull=False), name="manager_appointment_pair")),
        migrations.AddConstraint(model_name="player", constraint=models.CheckConstraint(condition=models.Q(jersey_number__isnull=True) | models.Q(jersey_number__range=(1, 99)), name="player_jersey_range")),
        migrations.AddConstraint(model_name="activeslot", constraint=models.CheckConstraint(condition=models.Q(slot_number__range=(1, 5)), name="active_slot_number_range")),
        migrations.AddConstraint(model_name="positiontype", constraint=models.CheckConstraint(condition=models.Q(id=1, label="Fullback") | models.Q(id=2, label="Wing") | models.Q(id=3, label="Centre") | models.Q(id=4, label="Halfback") | models.Q(id=5, label="Forward"), name="position_type_fixed_values")),
        migrations.AddConstraint(model_name="playerstatus", constraint=models.CheckConstraint(condition=models.Q(id=1, label="Active") | models.Q(id=2, label="Injured") | models.Q(id=3, label="Suspended") | models.Q(id=4, label="Released"), name="player_status_fixed_values")),
    ]
