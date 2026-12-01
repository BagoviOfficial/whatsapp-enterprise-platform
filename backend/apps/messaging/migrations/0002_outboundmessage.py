# Durable outbound message queue and delivery state.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("messaging", "0001_initial"),
        ("integrations", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="OutboundMessage",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("idempotency_key", models.CharField(max_length=128)),
                ("purpose", models.CharField(choices=[("service", "Service"), ("utility", "Utility"), ("marketing", "Marketing"), ("authentication", "Authentication")], max_length=24)),
                ("message_type", models.CharField(default="text", max_length=16)),
                ("body", models.TextField()),
                ("status", models.CharField(choices=[("queued", "Queued"), ("processing", "Processing"), ("accepted", "Accepted by provider"), ("delivered", "Delivered"), ("read", "Read"), ("failed", "Failed"), ("cancelled", "Cancelled")], default="queued", max_length=16)),
                ("attempt_count", models.PositiveSmallIntegerField(default=0)),
                ("max_attempts", models.PositiveSmallIntegerField(default=5)),
                ("next_attempt_at", models.DateTimeField(blank=True, null=True)),
                ("provider_message_id", models.CharField(blank=True, max_length=180)),
                ("error_code", models.CharField(blank=True, max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("accepted_at", models.DateTimeField(blank=True, null=True)),
                ("delivered_at", models.DateTimeField(blank=True, null=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("failed_at", models.DateTimeField(blank=True, null=True)),
                ("contact", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="outbound_messages", to="messaging.whatsappcontact")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="queued_whatsapp_messages", to=settings.AUTH_USER_MODEL)),
                ("integration", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="outbound_messages", to="integrations.integration")),
                ("organisation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="outbound_messages", to="organisations.organisation")),
            ],
        ),
        migrations.AddConstraint(
            model_name="outboundmessage",
            constraint=models.UniqueConstraint(fields=("organisation", "integration", "idempotency_key"), name="uniq_outbound_idempotency"),
        ),
        migrations.AddConstraint(
            model_name="outboundmessage",
            constraint=models.CheckConstraint(condition=models.Q(("attempt_count__lte", models.F("max_attempts"))), name="outbound_attempts_lte_max"),
        ),
        migrations.AddIndex(
            model_name="outboundmessage",
            index=models.Index(fields=["organisation", "created_at"], name="out_org_created_idx"),
        ),
        migrations.AddIndex(
            model_name="outboundmessage",
            index=models.Index(fields=["integration", "status", "next_attempt_at"], name="out_int_status_idx"),
        ),
        migrations.AddIndex(
            model_name="outboundmessage",
            index=models.Index(fields=["provider_message_id"], name="out_provider_msg_idx"),
        ),
    ]
