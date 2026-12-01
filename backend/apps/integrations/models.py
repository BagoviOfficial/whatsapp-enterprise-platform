import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Integration(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        DISABLED = "disabled", "Disabled"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        "organisations.Organisation",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="integrations",
    )
    provider = models.CharField(max_length=50)
    slug = models.SlugField(max_length=80)
    display_name = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    config = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="created_integrations",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="updated_integrations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["provider", "display_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "provider", "slug"],
                condition=Q(organisation__isnull=False),
                name="uniq_org_provider_integration",
            ),
            models.UniqueConstraint(
                fields=["provider", "slug"],
                condition=Q(organisation__isnull=True),
                name="uniq_platform_provider_integration",
            ),
        ]
        indexes = [
            models.Index(fields=["organisation", "status", "provider"], name="int_org_stat_prov_idx"),
        ]

    @property
    def scope(self):
        return "platform" if self.organisation_id is None else "organisation"

    def __str__(self):
        return f"{self.display_name} ({self.provider})"


class IntegrationCredential(models.Model):
    """Encrypted credential envelope; plaintext is never stored in this model."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    integration = models.OneToOneField(
        Integration, on_delete=models.CASCADE, related_name="credential",
    )
    key_version = models.CharField(max_length=40)
    encrypted_payload = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Credential for {self.integration_id}"
