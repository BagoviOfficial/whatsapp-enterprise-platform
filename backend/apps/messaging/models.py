import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class MessagingPolicy(models.Model):
    """Organisation-level defaults. Messaging is disabled until explicitly enabled."""
    organisation = models.OneToOneField(
        "organisations.Organisation", on_delete=models.CASCADE, related_name="messaging_policy"
    )
    enabled = models.BooleanField(default=False)
    require_opt_in = models.BooleanField(default=True)
    enforce_24_hour_window = models.BooleanField(default=True)
    allow_freeform_inside_window = models.BooleanField(default=True)
    require_approved_template_outside_window = models.BooleanField(default=True)
    allow_marketing = models.BooleanField(default=False)
    max_message_length = models.PositiveIntegerField(default=4096)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Messaging policy: {self.organisation_id}"


class WhatsAppContact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey(
        "organisations.Organisation", on_delete=models.CASCADE, related_name="whatsapp_contacts"
    )
    integration = models.ForeignKey(
        "integrations.Integration", on_delete=models.CASCADE, related_name="whatsapp_contacts"
    )
    wa_id = models.CharField(max_length=32)
    display_name = models.CharField(max_length=160, blank=True)
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    last_inbound_message_id = models.CharField(max_length=180, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organisation", "integration", "wa_id"], name="uniq_org_integration_wa_contact")
        ]
        indexes = [models.Index(fields=["organisation", "wa_id"], name="msg_org_wa_idx")]

    def __str__(self):
        return self.wa_id


class WhatsAppConsent(models.Model):
    class Purpose(models.TextChoices):
        SERVICE = "service", "Service"
        UTILITY = "utility", "Utility"
        MARKETING = "marketing", "Marketing"
        AUTHENTICATION = "authentication", "Authentication"

    class Status(models.TextChoices):
        GRANTED = "granted", "Granted"
        REVOKED = "revoked", "Revoked"

    contact = models.ForeignKey(WhatsAppContact, on_delete=models.CASCADE, related_name="consents")
    purpose = models.CharField(max_length=24, choices=Purpose.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.GRANTED)
    source = models.CharField(max_length=80, blank=True)
    evidence_reference = models.CharField(max_length=180, blank=True)
    granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["contact", "purpose"], name="uniq_contact_consent_purpose")]

    def __str__(self):
        return f"{self.contact.wa_id}: {self.purpose} ({self.status})"


class WhatsAppTemplate(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PAUSED = "paused", "Paused"

    class Category(models.TextChoices):
        MARKETING = "marketing", "Marketing"
        UTILITY = "utility", "Utility"
        AUTHENTICATION = "authentication", "Authentication"

    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE, related_name="whatsapp_templates")
    integration = models.ForeignKey("integrations.Integration", on_delete=models.CASCADE, related_name="whatsapp_templates")
    name = models.CharField(max_length=512)
    language = models.CharField(max_length=16)
    category = models.CharField(max_length=24, choices=Category.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    provider_template_id = models.CharField(max_length=180, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organisation", "integration", "name", "language"], name="uniq_org_integration_template")]

    def __str__(self):
        return f"{self.name} ({self.language})"


class WebhookEvent(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSED = "processed", "Processed"
        IGNORED = "ignored", "Ignored"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE, related_name="whatsapp_webhook_events")
    integration = models.ForeignKey("integrations.Integration", on_delete=models.CASCADE, related_name="webhook_events")
    event_key = models.CharField(max_length=255)
    event_type = models.CharField(max_length=48)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RECEIVED)
    payload_sha256 = models.CharField(max_length=64)
    external_message_id = models.CharField(max_length=180, blank=True)
    wa_id = models.CharField(max_length=32, blank=True)
    event_timestamp = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["integration", "event_key"], name="uniq_integration_webhook_event")]
        indexes = [
            models.Index(fields=["organisation", "received_at"], name="msg_org_webhook_idx"),
            models.Index(fields=["integration", "status"], name="msg_webhook_status_idx"),
        ]

    def __str__(self):
        return f"{self.event_type}: {self.event_key}"


class OutboundMessage(models.Model):
    """Durable outbound work item. Body is never included in task payloads or logs."""
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        ACCEPTED = "accepted", "Accepted by provider"
        DELIVERED = "delivered", "Delivered"
        READ = "read", "Read"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE, related_name="outbound_messages")
    integration = models.ForeignKey("integrations.Integration", on_delete=models.PROTECT, related_name="outbound_messages")
    contact = models.ForeignKey(WhatsAppContact, on_delete=models.PROTECT, related_name="outbound_messages")
    idempotency_key = models.CharField(max_length=128)
    purpose = models.CharField(max_length=24, choices=WhatsAppConsent.Purpose.choices)
    message_type = models.CharField(max_length=16, default="text")
    body = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=180, blank=True)
    error_code = models.CharField(max_length=64, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="queued_whatsapp_messages")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organisation", "integration", "idempotency_key"], name="uniq_outbound_idempotency"),
            models.CheckConstraint(condition=Q(attempt_count__lte=models.F("max_attempts")), name="outbound_attempts_lte_max"),
        ]
        indexes = [
            models.Index(fields=["organisation", "created_at"], name="out_org_created_idx"),
            models.Index(fields=["integration", "status", "next_attempt_at"], name="out_int_status_idx"),
            models.Index(fields=["provider_message_id"], name="out_provider_msg_idx"),
        ]

    def __str__(self):
        return f"{self.pk}: {self.status}"
