"""Durable, policy-gated outbound message enqueueing."""
import hashlib
import re
from datetime import timedelta

import redis
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import OutboundMessage, WhatsAppContact
from .policy import evaluate_outbound_message


class OutboundEnqueueError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


WA_ID_PATTERN = re.compile(r"^[1-9][0-9]{7,14}$")


def _consume_rate_limit(organisation_id, integration_id):
    """Distributed fixed-window limit; Redis failure deliberately blocks enqueueing."""
    client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2)
    window = int(timezone.now().timestamp() // 60)
    limit = int(getattr(settings, "OUTBOUND_MESSAGES_PER_ORG_PER_MINUTE", 60))
    key = f"bagovi:outbound:org:{organisation_id}:integration:{integration_id}:{window}"
    try:
        with client.pipeline() as pipe:
            pipe.incr(key)
            pipe.expire(key, 120)
            count, _ = pipe.execute()
    except redis.RedisError as exc:
        raise OutboundEnqueueError("rate_limiter_unavailable", "Messaging is temporarily unavailable.") from exc
    finally:
        client.close()
    if count > limit:
        raise OutboundEnqueueError("rate_limit_exceeded", "The organisation messaging rate limit has been reached.")


def enqueue_text_message(*, organisation_id, integration_id, recipient_wa_id, purpose,
                         body, idempotency_key, actor=None):
    if not isinstance(idempotency_key, str) or not 8 <= len(idempotency_key) <= 128:
        raise OutboundEnqueueError("invalid_idempotency_key", "An idempotency key between 8 and 128 characters is required.")
    if not WA_ID_PATTERN.fullmatch(recipient_wa_id or ""):
        raise OutboundEnqueueError("invalid_recipient", "The recipient number is invalid.")
    if not isinstance(body, str) or not body.strip():
        raise OutboundEnqueueError("message_empty", "A non-empty message is required.")

    contact = WhatsAppContact.objects.filter(
        organisation_id=organisation_id, integration_id=integration_id, wa_id=recipient_wa_id
    ).first()
    if contact is None:
        raise OutboundEnqueueError("contact_unknown", "The recipient is not registered for this integration.")

    decision = evaluate_outbound_message(
        integration_id=integration_id, organisation_id=organisation_id,
        recipient_wa_id=recipient_wa_id, purpose=purpose, message_type="text", message_text=body,
    )
    if not decision.allowed:
        raise OutboundEnqueueError(decision.code, decision.reason)

    existing = OutboundMessage.objects.filter(
        organisation_id=organisation_id, integration_id=integration_id,
        idempotency_key=idempotency_key,
    ).first()
    if existing:
        return existing, False

    _consume_rate_limit(organisation_id, integration_id)
    try:
        with transaction.atomic():
            message = OutboundMessage.objects.create(
                organisation_id=organisation_id, integration_id=integration_id,
                contact=contact, idempotency_key=idempotency_key,
                purpose=purpose, message_type="text", body=body,
                created_by=actor if getattr(actor, "is_authenticated", False) else None,
            )
            # Queue only the opaque message identifier, never recipient/body/credentials.
            transaction.on_commit(lambda: _dispatch(str(message.pk)))
    except IntegrityError:
        message = OutboundMessage.objects.get(
            organisation_id=organisation_id, integration_id=integration_id,
            idempotency_key=idempotency_key,
        )
        return message, False
    return message, True


def _dispatch(message_id):
    from .tasks import deliver_outbound_message
    deliver_outbound_message.apply_async(args=[message_id])
