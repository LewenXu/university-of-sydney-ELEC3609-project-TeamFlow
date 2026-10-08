from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate


def seed_reference_values(sender, using, apps=None, **kwargs):
    """Restore fixed dictionaries after migrate/flush without assuming HEAD.

    The signal receives historical apps: a rollback to 0002 has no reference
    models, even though the current Python model module defines them.
    """
    apps = apps or sender.apps
    try:
        position = apps.get_model("core", "PositionType")
        status = apps.get_model("core", "PlayerStatus")
    except LookupError:
        return
    tables = connections[using].introspection.table_names()
    if position._meta.db_table not in tables or status._meta.db_table not in tables:
        return
    for pk, label in enumerate(["Fullback", "Wing", "Centre", "Halfback", "Forward"], 1):
        position.objects.using(using).get_or_create(pk=pk, defaults={"label": label})
    for pk, label in enumerate(["Active", "Injured", "Suspended", "Released"], 1):
        status.objects.using(using).get_or_create(pk=pk, defaults={"label": label})


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "TeamFlow Core"

    def ready(self):
        post_migrate.connect(seed_reference_values, sender=self, dispatch_uid="core.seed_reference_values")
