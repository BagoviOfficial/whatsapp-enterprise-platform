import base64
import hashlib
import hmac
import json
import os
import time
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.integrations.crypto import encrypt_credentials
from apps.integrations.models import Integration, IntegrationCredential
from apps.organisations.models import Membership, Organisation
from django.contrib.auth import get_user_model
from .models import MessagingPolicy, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate, WebhookEvent
from .policy import evaluate_outbound_message


class MessagingEngineTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.key = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
        self.key_settings = {
            "INTEGRATION_CREDENTIAL_KEYS": {"test-v1": self.key},
            "INTEGRATION_CREDENTIAL_ACTIVE_KEY": "test-v1",
        }
        self.organisation = Organisation.objects.create(
            name="Messaging Org", slug="messaging-org", status=Organisation.Status.ACTIVE
        )
        self.integration = Integration.objects.create(
            organisation=self.organisation, provider="meta_whatsapp", slug="primary",
            display_name="Primary WhatsApp", status=Integration.Status.ACTIVE,
        )
        with override_settings(**self.key_settings):
            version, envelope = encrypt_credentials(self.integration, {
                "access_token": "test-access-token",
                "phone_number_id": "123456789012345",
                "app_secret": "test-app-secret",
                "webhook_verify_token": "test-verify-token",
            })
        IntegrationCredential.objects.create(
            integration=self.integration, key_version=version, encrypted_payload=envelope
        )
        self.client = APIClient()

    def sign(self, body):
        digest = hmac.new(b"test-app-secret", body, hashlib.sha256).hexdigest()
        return "sha256=" + digest

    def test_webhook_verification_challenge(self):
        with override_settings(**self.key_settings):
            response = self.client.get(
                f"/api/webhooks/meta/{self.integration.pk}/",
                {"hub.mode": "subscribe", "hub.verify_token": "test-verify-token", "hub.challenge": "challenge-123"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode(), "challenge-123")

    def test_webhook_rejects_invalid_signature(self):
        with override_settings(**self.key_settings):
            response = self.client.post(
                f"/api/webhooks/meta/{self.integration.pk}/", data=b'{"object":"whatsapp_business_account"}',
                content_type="application/json", HTTP_X_HUB_SIGNATURE_256="sha256=invalid",
            )
        self.assertEqual(response.status_code, 403)

    def test_signed_inbound_message_is_idempotently_recorded_without_body_storage(self):
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{"changes": [{"field": "messages", "value": {
                "metadata": {"phone_number_id": "123456789012345"},
                "contacts": [{"wa_id": "254712345678", "profile": {"name": "Test Contact"}}],
                "messages": [{"from": "254712345678", "id": "wamid.test-001", "timestamp": str(int(time.time())), "type": "text", "text": {"body": "private message body"}}],
            }}]}],
        }
        body = json.dumps(payload).encode()
        with override_settings(**self.key_settings):
            first = self.client.post(
                f"/api/webhooks/meta/{self.integration.pk}/", data=body,
                content_type="application/json", HTTP_X_HUB_SIGNATURE_256=self.sign(body),
            )
            second = self.client.post(
                f"/api/webhooks/meta/{self.integration.pk}/", data=body,
                content_type="application/json", HTTP_X_HUB_SIGNATURE_256=self.sign(body),
            )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["events_recorded"], 1)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["events_recorded"], 0)
        self.assertEqual(WebhookEvent.objects.count(), 1)
        self.assertEqual(WhatsAppContact.objects.count(), 1)
        self.assertNotIn("private message body", str(WebhookEvent.objects.values().first()))

    def test_webhook_rejects_mismatched_phone_number_id(self):
        payload = {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {"metadata": {"phone_number_id": "wrong"}}}]}]}
        body = json.dumps(payload).encode()
        with override_settings(**self.key_settings):
            response = self.client.post(
                f"/api/webhooks/meta/{self.integration.pk}/", data=body,
                content_type="application/json", HTTP_X_HUB_SIGNATURE_256=self.sign(body),
            )
        self.assertEqual(response.status_code, 403)

    def test_opt_out_keyword_revokes_all_existing_consent_purposes(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration, wa_id="254712345678"
        )
        consent = WhatsAppConsent.objects.create(
            contact=contact, purpose="marketing", status="granted", granted_at=timezone.now()
        )
        payload = {
            "object": "whatsapp_business_account",
            "entry": [{"changes": [{"value": {
                "metadata": {"phone_number_id": "123456789012345"},
                "messages": [{"from": "254712345678", "id": "wamid.optout-001", "timestamp": str(int(time.time())), "type": "text", "text": {"body": "STOP"}}],
            }}]}],
        }
        body = json.dumps(payload).encode()
        with override_settings(**self.key_settings):
            response = self.client.post(
                f"/api/webhooks/meta/{self.integration.pk}/", data=body,
                content_type="application/json", HTTP_X_HUB_SIGNATURE_256=self.sign(body),
            )
        self.assertEqual(response.status_code, 200)
        consent.refresh_from_db()
        self.assertEqual(consent.status, WhatsAppConsent.Status.REVOKED)
        self.assertIsNotNone(consent.revoked_at)

    def test_policy_fails_closed_until_enabled_and_requires_consent(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration, wa_id="254712345678",
            last_inbound_at=timezone.now(),
        )
        decision = evaluate_outbound_message(
            integration_id=self.integration.pk, organisation_id=self.organisation.pk,
            recipient_wa_id=contact.wa_id, purpose="service", message_text="Hello",
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.code, "messaging_disabled")
        policy = MessagingPolicy.objects.get(organisation=self.organisation)
        policy.enabled = True
        policy.save(update_fields=["enabled", "updated_at"])
        decision = evaluate_outbound_message(
            integration_id=self.integration.pk, organisation_id=self.organisation.pk,
            recipient_wa_id=contact.wa_id, purpose="service", message_text="Hello",
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.code, "consent_missing")

    def test_policy_allows_consented_freeform_inside_24_hour_window(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration, wa_id="254712345678",
            last_inbound_at=timezone.now(),
        )
        WhatsAppConsent.objects.create(
            contact=contact, purpose="service", status="granted", granted_at=timezone.now(),
            source="customer_request",
        )
        MessagingPolicy.objects.create(organisation=self.organisation, enabled=True)
        decision = evaluate_outbound_message(
            integration_id=self.integration.pk, organisation_id=self.organisation.pk,
            recipient_wa_id=contact.wa_id, purpose="service", message_text="Hello",
        )
        self.assertTrue(decision.allowed)

    def test_policy_requires_approved_template_outside_24_hour_window(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration, wa_id="254712345678",
            last_inbound_at=timezone.now() - timedelta(hours=25),
        )
        WhatsAppConsent.objects.create(contact=contact, purpose="utility", status="granted")
        MessagingPolicy.objects.create(organisation=self.organisation, enabled=True)
        decision = evaluate_outbound_message(
            integration_id=self.integration.pk, organisation_id=self.organisation.pk,
            recipient_wa_id=contact.wa_id, purpose="utility", message_text="Your update",
        )
        self.assertFalse(decision.allowed)
        self.assertTrue(decision.requires_template)
        WhatsAppTemplate.objects.create(
            organisation=self.organisation, integration=self.integration, name="order_update",
            language="en", category="utility", status="approved", approved_at=timezone.now(),
        )
        decision = evaluate_outbound_message(
            integration_id=self.integration.pk, organisation_id=self.organisation.pk,
            recipient_wa_id=contact.wa_id, purpose="utility", message_type="template",
            template_name="order_update", template_language="en",
        )
        self.assertTrue(decision.allowed)
