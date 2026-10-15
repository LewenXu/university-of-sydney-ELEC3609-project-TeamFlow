import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_srs_reference_schema"),
    ]

    operations = [
        migrations.CreateModel(
            name="ExternalApiRefreshLease",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "provider",
                    models.CharField(max_length=40),
                ),
                (
                    "cache_key",
                    models.CharField(max_length=120),
                ),
                (
                    "owner",
                    models.CharField(
                        blank=True,
                        default="",
                        max_length=32,
                    ),
                ),
                (
                    "expires_at",
                    models.DateTimeField(
                        default=django.utils.timezone.now,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("provider", "cache_key"),
                        name="unique_external_api_refresh_lease",
                    ),
                ],
            },
        ),
    ]