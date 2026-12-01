"""Celery delivery workers. Task payloads contain only an outbound message UUID."""
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_event
from apps.integrations.execution import IntegrationExecutionError, prepare_provider_execution
from apps.integrations.providers.base import ProviderError
from .models import OutboundMessage


MAX_BACKOFF_SECONDS = 900
PROCESSING_LEASE = timedelta(minutes=10)


def _safe_error_code(exc):
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code.replace("_", "").isalnum():
        return code[:64]
    return "provider_error"


@shared_task(bind=True, acks_late=True, reject_on_worker_lost=True, time_limit=90, soft_time_limit=75)
def deliver_outbound_message(self, message_id):
    now = timezone.now()
    with transaction.atomic():
        message = OutboundMessage.objects.select_for_update().select_related(
            "organisation", "integration", "contact"
        ).filter(pk=message_id).first()
        if message is None or message.status not in {
            OutboundMessage.Status.QUEUED, OutboundMessage.Status.PROCESSING
        }:
            return {"status": "ignored"}
        if message.next_attempt_at and message.next_attempt_at > now:
            return {"status": "deferred"}
        if message.status == OutboundMessage.Status.PROCESSING and message.updated_at > now - PROCESSING_LEASE:
            return {"status": "already_processing"}
        if message.attempt_count >= message.max_attempts:
            message.status = OutboundMessage.Status.FAILED
            message.error_code = "retry_limit_reached"
            message.failed_at = now
            message.save(update_fields=["status", "error_code", "failed_at", "updated_at"])
            return {"status": "failed"}
        message.status = OutboundMessage.Status.PROCESSING
        message.attempt_count += 1
        message.error_code = ""
        message.save(update_fields=["status", "attempt_count", "error_code", "updated_at"])
        organisation_id = str(message.organisation_id)
        integration_id = str(message.integration_id)
        recipient = message.contact.wa_id
        body = message.body

    try:
        adapter, context = prepare_provider_execution(
            integration_id=integration_id, organisation_id=organisation_id,
            expected_provider="meta_whatsapp",
        )
        # Re-evaluate policy immediately before the provider operation.
        from .policy import evaluate_outbound_message
        decision = evaluate_outbound_message(
            integration_id=integration_id, organisation_id=organisation_id,
            recipient_wa_id=recipient, purpose=message.purpose,
            message_type="text", message_text=body,
        )
        if not decision.allowed:
            with transaction.atomic():
                locked = OutboundMessage.objects.select_for_update().get(pk=message_id)
                locked.status = OutboundMessage.Status.CANCELLED
                locked.error_code = decision.code[:64]
                locked.save(update_fields=["status", "error_code", "updated_at"])
            return {"status": "cancelled", "reason": decision.code}

        result = adapter.send_text(context, recipient=recipient, message=body)
        provider_id = result.get("provider_message_id", "")
        with transaction.atomic():
            locked = OutboundMessage.objects.select_for_update().get(pk=message_id)
            if locked.status == OutboundMessage.Status.PROCESSING:
                locked.status = OutboundMessage.Status.ACCEPTED
                locked.provider_message_id = str(provider_id)[:180]
                locked.accepted_at = timezone.now()
                locked.next_attempt_at = None
                locked.save(update_fields=[
                    "status", "provider_message_id", "accepted_at", "next_attempt_at", "updated_at"
                ])
                record_event(
                    actor=None, action="messaging.outbound_accepted",
                    organisation_id=locked.organisation_id, target=locked,
                    metadata={"integration_id": integration_id, "provider": "meta_whatsapp"},
                )
        return {"status": "accepted"}
    except (IntegrationExecutionError, ProviderError) as exc:
        retryable = bool(getattr(exc, "retryable", False))
        code = _safe_error_code(exc)
        with transaction.atomic():
            locked = OutboundMessage.objects.select_for_update().get(pk=message_id)
            if locked.status != OutboundMessage.Status.PROCESSING:
                return {"status": locked.status}
            if retryable and locked.attempt_count < locked.max_attempts:
                delay = min(2 ** locked.attempt_count, MAX_BACKOFF_SECONDS)
                locked.status = OutboundMessage.Status.QUEUED
                locked.error_code = code
                locked.next_attempt_at = timezone.now() + timedelta(seconds=delay)
                locked.save(update_fields=["status", "error_code", "next_attempt_at", "updated_at"])
                transaction.on_commit(
                    lambda: deliver_outbound_message.apply_async(args=[str(locked.pk)], countdown=delay)
                )
                return {"status": "retry_scheduled"}
            locked.status = OutboundMessage.Status.FAILED
            locked.error_code = code
            locked.failed_at = timezone.now()
            locked.next_attempt_at = None
            locked.save(update_fields=["status", "error_code", "failed_at", "next_attempt_at", "updated_at"])
            record_event(
                actor=None, action="messaging.outbound_failed",
                organisation_id=locked.organisation_id, target=locked,
                metadata={"integration_id": integration_id, "error_code": code},
            )
        return {"status": "failed"}


@shared_task
def sweep_outbound_messages():
    """Recover queued work and stale processing leases after worker interruption."""
    now = timezone.now()
    stale_before = now - PROCESSING_LEASE
    recovered = 0
    candidates = OutboundMessage.objects.filter(
        status=OutboundMessage.Status.QUEUED, next_attempt_at__isnull=True
    ) | OutboundMessage.objects.filter(
        status=OutboundMessage.Status.QUEUED, next_attempt_at__lte=now
    ) | OutboundMessage.objects.filter(
        status=OutboundMessage.Status.PROCESSING, updated_at__lte=stale_before
    )
    for message_id in candidates.values_list("pk", flat=True)[:500]:
        deliver_outbound_message.apply_async(args=[str(message_id)])
        recovered += 1
    return {"dispatched": recovered}
