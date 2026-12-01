# Initial messaging governance, consent and webhook event schema.
import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("organisations", "0001_initial"),
        ("integrations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="MessagingPolicy",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("enabled", models.BooleanField(default=False)),
                ("require_opt_in", models.BooleanField(default=True)),
                ("enforce_24_hour_window", models.BooleanField(default=True)),
                ("allow_freeform_inside_window", models.BooleanField(default=True)),
                ("require_approved_template_outside_window", models.BooleanField(default=True)),
                ("allow_marketing", models.BooleanField(default=False)),
                ("max_message_length", models.PositiveIntegerField(default=4096)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("organisation", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="messaging_policy", to="organisations.organisation")),
            ],
        ),
        migrations.CreateModel(
            name="WhatsAppContact",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("wa_id", models.CharField(max_length=32)),
                ("display_name", models.CharField(blank=True, max_length=160)),
                ("last_inbound_at", models.DateTimeField(blank=True, null=True)),
                ("last_inbound_message_id", models.CharField(blank=True, max_length=180)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("integration", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="whatsapp_contacts", to="integrations.integration")),
                ("organisation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="whatsapp_contacts", to="organisations.organisation")),
            ],
        ),
        migrations.CreateModel(
            name="WhatsAppConsent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("purpose", models.CharField(choices=[("service", "Service"), ("utility", "Utility"), ("marketing", "Marketing"), ("authentication", "Authentication")], max_length=24)),
                ("status", models.CharField(choices=[("granted", "Granted"), ("revoked", "Revoked")], default="granted", max_length=12)),
                ("source", models.CharField(blank=True, max_length=80)),
                ("evidence_reference", models.CharField(blank=True, max_length=180)),
                ("granted_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("contact", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="consents", to="messaging.whatsappcontact")),
            ],
        ),
        migrations.CreateModel(
            name="WhatsAppTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=512)),
                ("language", models.CharField(max_length=16)),
                ("category", models.CharField(choices=[("marketing", "Marketing"), ("utility", "Utility"), ("authentication", "Authentication")], max_length=24)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("paused", "Paused")], default="pending", max_length=12)),
                ("provider_template_id", models.CharField(blank=True, max_length=180)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("integration", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="whatsapp_templates", to="integrations.integration")),
                ("organisation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="whatsapp_templates", to="organisations.organisation")),
            ],
        ),
        migrations.CreateModel(
            name="WebhookEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("event_key", models.CharField(max_length=255)),
                ("event_type", models.CharField(max_length=48)),
                ("status", models.CharField(choices=[("received", "Received"), ("processed", "Processed"), ("ignored", "Ignored"), ("failed", "Failed")], default="received", max_length=12)),
                ("payload_sha256", models.CharField(max_length=64)),
                ("external_message_id", models.CharField(blank=True, max_length=180)),
                ("wa_id", models.CharField(blank=True, max_length=32)),
                ("event_timestamp", models.DateTimeField(blank=True, null=True)),
                ("received_at", models.DateTimeField(auto_now_add=True)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("error_code", models.CharField(blank=True, max_length=64)),
                ("integration", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="webhook_events", to="integrations.integration")),
                ("organisation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="whatsapp_webhook_events", to="organisations.organisation")),
            ],
        ),
        migrations.AddConstraint(
            model_name="whatsappcontact",
            constraint=models.UniqueConstraint(fields=("organisation", "integration", "wa_id"), name="uniq_org_integration_wa_contact"),
        ),
        migrations.AddIndex(
            model_name="whatsappcontact",
            index=models.Index(fields=["organisation", "wa_id"], name="msg_org_wa_idx"),
        ),
        migrations.AddConstraint(
            model_name="whatsappconsent",
            constraint=models.UniqueConstraint(fields=("contact", "purpose"), name="uniq_contact_consent_purpose"),
        ),
        migrations.AddConstraint(
            model_name="whatsapptemplate",
            constraint=models.UniqueConstraint(fields=("organisation", "integration", "name", "language"), name="uniq_org_integration_template"),
        ),
        migrations.AddConstraint(
            model_name="webhookevent",
            constraint=models.UniqueConstraint(fields=("integration", "event_key"), name="uniq_integration_webhook_event"),
        ),
        migrations.AddIndex(
            model_name="webhookevent",
            index=models.Index(fields=["organisation", "received_at"], name="msg_org_webhook_idx"),
        ),
        migrations.AddIndex(
            model_name="webhookevent",
            index=models.Index(fields=["integration", "status"], name="msg_webhook_status_idx"),
        ),
    ]
