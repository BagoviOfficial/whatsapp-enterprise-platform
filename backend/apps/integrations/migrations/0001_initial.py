# Initial migration for the integration registry and encrypted credential vault.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("organisations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Integration",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("provider", models.CharField(max_length=50)),
                ("slug", models.SlugField(max_length=80)),
                ("display_name", models.CharField(max_length=120)),
                ("description", models.CharField(blank=True, max_length=500)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("active", "Active"), ("disabled", "Disabled"), ("error", "Error")], default="draft", max_length=16)),
                ("config", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_integrations", to=settings.AUTH_USER_MODEL)),
                ("organisation", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="integrations", to="organisations.organisation")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_integrations", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["provider", "display_name"]},
        ),
        migrations.CreateModel(
            name="IntegrationCredential",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("key_version", models.CharField(max_length=40)),
                ("encrypted_payload", models.TextField()),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("integration", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="credential", to="integrations.integration")),
            ],
        ),
        migrations.AddConstraint(
            model_name="integration",
            constraint=models.UniqueConstraint(condition=models.Q(("organisation__isnull", False)), fields=("organisation", "provider", "slug"), name="uniq_org_provider_integration"),
        ),
        migrations.AddConstraint(
            model_name="integration",
            constraint=models.UniqueConstraint(condition=models.Q(("organisation__isnull", True)), fields=("provider", "slug"), name="uniq_platform_provider_integration"),
        ),
        migrations.AddIndex(
            model_name="integration",
            index=models.Index(fields=["organisation", "status", "provider"], name="integrations_organis_5e7a9b_idx"),
        ),
    ]
