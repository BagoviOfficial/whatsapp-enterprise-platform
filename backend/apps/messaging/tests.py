import base64
import hashlib
import hmac
import json
import os
import time
from unittest.mock import Mock, patch
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.integrations.crypto import encrypt_credentials
from apps.integrations.models import Integration, IntegrationCredential
from apps.organisations.models import Membership, Organisation
from django.contrib.auth import get_user_model
from .models import MessagingPolicy, OutboundMessage, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate, WebhookEvent
from .policy import evaluate_outbound_message
from .services import OutboundEnqueueError, enqueue_text_message
from apps.integrations.providers.base import ProviderError
from .webhooks import _update_outbound_status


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


    def _prepare_allowed_contact(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration,
            wa_id="254712345678", last_inbound_at=timezone.now(),
        )
        WhatsAppConsent.objects.create(
            contact=contact, purpose="service", status="granted",
            granted_at=timezone.now(), source="customer_request",
        )
        MessagingPolicy.objects.create(organisation=self.organisation, enabled=True)
        return contact

    def test_enqueue_denies_policy_failure_before_persisting_message(self):
        contact = WhatsAppContact.objects.create(
            organisation=self.organisation, integration=self.integration, wa_id="254712345678",
            last_inbound_at=timezone.now(),
        )
        MessagingPolicy.objects.create(organisation=self.organisation, enabled=True)
        with self.assertRaises(OutboundEnqueueError) as error:
            enqueue_text_message(
                organisation_id=self.organisation.pk, integration_id=self.integration.pk,
                recipient_wa_id=contact.wa_id, purpose="service", body="Hello",
                idempotency_key="policy-denial-001",
            )
        self.assertEqual(error.exception.code, "consent_missing")
        self.assertEqual(OutboundMessage.objects.count(), 0)

    @patch("apps.messaging.services._consume_rate_limit")
    @patch("apps.messaging.services._dispatch")
    def test_enqueue_is_idempotent(self, dispatch, rate_limit):
        contact = self._prepare_allowed_contact()
        kwargs = dict(
            organisation_id=self.organisation.pk, integration_id=self.integration.pk,
            recipient_wa_id=contact.wa_id, purpose="service", body="Hello",
            idempotency_key="idempotency-001",
        )
        first, created_first = enqueue_text_message(**kwargs)
        second, created_second = enqueue_text_message(**kwargs)
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(OutboundMessage.objects.count(), 1)
        rate_limit.assert_called_once()
        dispatch.assert_not_called()

    @patch("apps.messaging.tasks.prepare_provider_execution")
    @patch("apps.messaging.policy.evaluate_outbound_message")
    def test_worker_marks_provider_accepted(self, evaluate, prepare):
        contact = self._prepare_allowed_contact()
        message = OutboundMessage.objects.create(
            organisation=self.organisation, integration=self.integration, contact=contact,
            idempotency_key="worker-accept-001", purpose="service", body="Hello",
        )
        evaluate.return_value = Mock(allowed=True)
        adapter = Mock()
        adapter.send_text.return_value = {"accepted": True, "provider_message_id": "wamid.accepted-001"}
        prepare.return_value = (adapter, Mock())
        from .tasks import deliver_outbound_message
        result = deliver_outbound_message.run(str(message.pk))
        message.refresh_from_db()
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(message.status, OutboundMessage.Status.ACCEPTED)
        self.assertEqual(message.provider_message_id, "wamid.accepted-001")
        self.assertEqual(message.attempt_count, 1)

    @patch("apps.messaging.tasks.prepare_provider_execution")
    @patch("apps.messaging.policy.evaluate_outbound_message")
    def test_worker_schedules_bounded_retry_for_transient_provider_error(self, evaluate, prepare):
        contact = self._prepare_allowed_contact()
        message = OutboundMessage.objects.create(
            organisation=self.organisation, integration=self.integration, contact=contact,
            idempotency_key="worker-retry-001", purpose="service", body="Hello",
        )
        evaluate.return_value = Mock(allowed=True)
        adapter = Mock()
        adapter.send_text.side_effect = ProviderError("Temporary provider outage", code="meta_http_503", retryable=True)
        prepare.return_value = (adapter, Mock())
        from .tasks import deliver_outbound_message
        result = deliver_outbound_message.run(str(message.pk))
        message.refresh_from_db()
        self.assertEqual(result["status"], "retry_scheduled")
        self.assertEqual(message.status, OutboundMessage.Status.QUEUED)
        self.assertEqual(message.attempt_count, 1)
        self.assertIsNotNone(message.next_attempt_at)
        self.assertEqual(message.error_code, "meta_http_503")

    def test_tenant_scope_prevents_cross_organisation_contact_resolution(self):
        contact = self._prepare_allowed_contact()
        other = Organisation.objects.create(name="Other Org", slug="other-org", status=Organisation.Status.ACTIVE)
        with self.assertRaises(OutboundEnqueueError) as error:
            enqueue_text_message(
                organisation_id=other.pk, integration_id=self.integration.pk,
                recipient_wa_id=contact.wa_id, purpose="service", body="Hello",
                idempotency_key="tenant-boundary-001",
            )
        self.assertEqual(error.exception.code, "contact_unknown")
        self.assertEqual(OutboundMessage.objects.count(), 0)


    def test_delivery_status_transitions_are_monotonic(self):
        contact = self._prepare_allowed_contact()
        message = OutboundMessage.objects.create(
            organisation=self.organisation, integration=self.integration, contact=contact,
            idempotency_key="delivery-status-001", purpose="service", body="Hello",
            status=OutboundMessage.Status.ACCEPTED, provider_message_id="wamid.delivery-001",
        )
        delivered_at = timezone.now()
        self.assertTrue(_update_outbound_status(
            integration=self.integration, external_id="wamid.delivery-001",
            status_value="delivered", event_at=delivered_at,
        ))
        message.refresh_from_db()
        self.assertEqual(message.status, OutboundMessage.Status.DELIVERED)
        self.assertFalse(_update_outbound_status(
            integration=self.integration, external_id="wamid.delivery-001",
            status_value="failed", event_at=timezone.now(),
        ))
        message.refresh_from_db()
        self.assertEqual(message.status, OutboundMessage.Status.DELIVERED)
