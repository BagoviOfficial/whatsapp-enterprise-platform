"""Public Meta webhook endpoints with signature verification and idempotent ingestion."""
import hashlib
import hmac
import json
import re
from datetime import datetime, timezone as datetime_timezone

from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.integrations.execution import IntegrationExecutionError, get_execution_context
from apps.integrations.models import Integration
from apps.organisations.models import Organisation
from apps.audit.services import record_event
from .models import OutboundMessage, WebhookEvent, WhatsAppConsent, WhatsAppContact


MAX_WEBHOOK_BYTES = 1_048_576


class MetaWebhookThrottle(AnonRateThrottle):
    scope = "meta_webhook"
WA_ID_PATTERN = re.compile(r"^[1-9][0-9]{7,14}$")


def _context(integration_id):
    integration = Integration.objects.select_related("organisation").filter(pk=integration_id).only("pk", "organisation_id", "organisation__status").first()
    if integration is None or integration.organisation_id is None or integration.organisation.status != Organisation.Status.ACTIVE:
        raise IntegrationExecutionError("Organisation-scoped integration not found.")
    return get_execution_context(
        integration_id=integration_id,
        organisation_id=integration.organisation_id,
        expected_provider="meta_whatsapp",
    )


def _timestamp(value):
    try:
        return datetime.fromtimestamp(int(value), tz=datetime_timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _signature_valid(body, signature, app_secret):
    if not isinstance(signature, str) or not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def _update_outbound_status(*, integration, external_id, status_value, event_at):
    """Apply monotonic provider delivery transitions without exposing webhook payloads."""
    message = OutboundMessage.objects.select_for_update().filter(
        integration=integration, provider_message_id=external_id
    ).first()
    if message is None:
        return False
    if status_value == "sent":
        if message.status in {OutboundMessage.Status.QUEUED, OutboundMessage.Status.PROCESSING}:
            message.status = OutboundMessage.Status.ACCEPTED
            message.accepted_at = event_at
        else:
            return False
    elif status_value == "delivered":
        if message.status in {OutboundMessage.Status.READ, OutboundMessage.Status.DELIVERED,
                              OutboundMessage.Status.CANCELLED, OutboundMessage.Status.FAILED}:
            return False
        message.status = OutboundMessage.Status.DELIVERED
        message.delivered_at = event_at
    elif status_value == "read":
        if message.status in {OutboundMessage.Status.READ, OutboundMessage.Status.CANCELLED,
                              OutboundMessage.Status.FAILED}:
            return False
        message.status = OutboundMessage.Status.READ
        message.read_at = event_at
    elif status_value == "failed":
        if message.status in {OutboundMessage.Status.DELIVERED, OutboundMessage.Status.READ,
                              OutboundMessage.Status.CANCELLED, OutboundMessage.Status.FAILED}:
            return False
        message.status = OutboundMessage.Status.FAILED
        message.failed_at = event_at
        message.error_code = "provider_delivery_failed"
    else:
        return False
    message.save(update_fields=[
        "status", "accepted_at", "delivered_at", "read_at", "failed_at",
        "error_code", "updated_at",
    ])
    return True


class MetaWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [MetaWebhookThrottle]

    def get(self, request, integration_id):
        try:
            context = _context(integration_id)
        except IntegrationExecutionError:
            return HttpResponse(status=404)
        if context.organisation_id is None:
            return HttpResponse(status=404)

        mode = request.query_params.get("hub.mode", "")
        supplied = request.query_params.get("hub.verify_token", "")
        expected = context.credentials.get("webhook_verify_token")
        challenge = request.query_params.get("hub.challenge", "")
        if (
            mode == "subscribe"
            and isinstance(expected, str)
            and expected
            and hmac.compare_digest(supplied, expected)
            and challenge
            and len(challenge) <= 256
        ):
            return HttpResponse(challenge, content_type="text/plain; charset=utf-8")
        return HttpResponse(status=403)

    def post(self, request, integration_id):
        body = request.body
        if not body or len(body) > MAX_WEBHOOK_BYTES:
            return HttpResponse(status=413 if len(body) > MAX_WEBHOOK_BYTES else 400)
        try:
            context = _context(integration_id)
        except IntegrationExecutionError:
            return HttpResponse(status=404)
        if context.organisation_id is None:
            return HttpResponse(status=404)

        app_secret = context.credentials.get("app_secret")
        if not isinstance(app_secret, str) or not app_secret:
            return HttpResponse(status=403)
        if not _signature_valid(body, request.headers.get("X-Hub-Signature-256", ""), app_secret):
            return HttpResponse(status=403)

        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return HttpResponse(status=400)
        if not isinstance(payload, dict) or payload.get("object") != "whatsapp_business_account":
            return HttpResponse(status=400)

        expected_phone_id = context.credentials.get("phone_number_id")
        if not isinstance(expected_phone_id, str) or not expected_phone_id:
            return HttpResponse(status=403)
        entries = payload.get("entry", [])
        if not isinstance(entries, list):
            return HttpResponse(status=400)
        # Validate every subscribed phone number before recording any event.
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            changes = entry.get("changes", [])
            if not isinstance(changes, list):
                return HttpResponse(status=400)
            for change in changes:
                if not isinstance(change, dict):
                    continue
                value = change.get("value")
                if not isinstance(value, dict):
                    continue
                metadata = value.get("metadata") or {}
                if not isinstance(metadata, dict) or metadata.get("phone_number_id") != expected_phone_id:
                    return HttpResponse(status=403)
        digest = hashlib.sha256(body).hexdigest()
        recorded = 0
        integration = Integration.objects.get(pk=integration_id)
        with transaction.atomic():
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                for change in entry.get("changes", []):
                    if not isinstance(change, dict):
                        continue
                    value = change.get("value")
                    if not isinstance(value, dict):
                        continue
                    contact_items = value.get("contacts", [])
                    if not isinstance(contact_items, list):
                        contact_items = []
                    contacts = {}
                    for item in contact_items:
                        if not isinstance(item, dict) or not isinstance(item.get("wa_id"), str):
                            continue
                        profile = item.get("profile") or {}
                        contacts[item["wa_id"]] = profile.get("name", "") if isinstance(profile, dict) else ""
                    messages = value.get("messages", [])
                    if not isinstance(messages, list):
                        messages = []
                    for message in messages:
                        if not isinstance(message, dict):
                            continue
                        external_id = message.get("id")
                        wa_id = message.get("from")
                        if not isinstance(external_id, str) or not external_id or not isinstance(wa_id, str) or not WA_ID_PATTERN.fullmatch(wa_id):
                            continue
                        event_key = "message:" + external_id
                        event, created = WebhookEvent.objects.get_or_create(
                            integration=integration,
                            event_key=event_key,
                            defaults={
                                "organisation_id": integration.organisation_id,
                                "event_type": "message." + str(message.get("type", "unknown"))[:32],
                                "payload_sha256": digest,
                                "external_message_id": external_id[:180],
                                "wa_id": wa_id,
                                "event_timestamp": _timestamp(message.get("timestamp")),
                                "status": WebhookEvent.Status.PROCESSED,
                                "processed_at": timezone.now(),
                            },
                        )
                        if created:
                            recorded += 1
                            incoming_at = event.event_timestamp or timezone.now()
                            contact, _ = WhatsAppContact.objects.get_or_create(
                                organisation_id=integration.organisation_id,
                                integration=integration,
                                wa_id=wa_id,
                                defaults={"display_name": str(contacts.get(wa_id, ""))[:160]},
                            )
                            if contact.last_inbound_at is None or incoming_at > contact.last_inbound_at:
                                contact.last_inbound_at = incoming_at
                                contact.last_inbound_message_id = external_id[:180]
                                if contacts.get(wa_id):
                                    contact.display_name = str(contacts[wa_id])[:160]
                                contact.save(update_fields=["last_inbound_at", "last_inbound_message_id", "display_name", "updated_at"])
                            message_text = message.get("text", {})
                            opt_out_text = message_text.get("body", "") if isinstance(message_text, dict) else ""
                            opt_out_keyword = opt_out_text.strip().upper() if isinstance(opt_out_text, str) else ""
                            if opt_out_keyword in {"STOP", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}:
                                granted_purposes = list(contact.consents.filter(
                                    status=WhatsAppConsent.Status.GRANTED
                                ).values_list("purpose", flat=True))
                                if granted_purposes:
                                    contact.consents.filter(
                                        status=WhatsAppConsent.Status.GRANTED
                                    ).update(
                                        status=WhatsAppConsent.Status.REVOKED,
                                        revoked_at=incoming_at,
                                    )
                                    record_event(
                                        actor=None,
                                        action="messaging.consent_revoked_by_keyword",
                                        organisation_id=integration.organisation_id,
                                        target=contact,
                                        metadata={"source": "inbound_opt_out_keyword", "purposes": granted_purposes},
                                    )

                    statuses = value.get("statuses", [])
                    if not isinstance(statuses, list):
                        statuses = []
                    for item in statuses:
                        if not isinstance(item, dict):
                            continue
                        external_id = item.get("id")
                        status_value = item.get("status")
                        if not isinstance(external_id, str) or not external_id or not isinstance(status_value, str):
                            continue
                        event_key = "status:" + external_id + ":" + status_value + ":" + str(item.get("timestamp", ""))
                        _, created = WebhookEvent.objects.get_or_create(
                            integration=integration,
                            event_key=event_key[:255],
                            defaults={
                                "organisation_id": integration.organisation_id,
                                "event_type": "status." + status_value[:32],
                                "payload_sha256": digest,
                                "external_message_id": external_id[:180],
                                "wa_id": str(item.get("recipient_id", ""))[:32],
                                "event_timestamp": _timestamp(item.get("timestamp")),
                                "status": WebhookEvent.Status.PROCESSED,
                                "processed_at": timezone.now(),
                            },
                        )
                        if created:
                            recorded += 1
                            event_at = _timestamp(item.get("timestamp")) or timezone.now()
                            _update_outbound_status(
                                integration=integration, external_id=external_id,
                                status_value=status_value, event_at=event_at,
                            )

        return JsonResponse({"status": "accepted", "events_recorded": recorded})
