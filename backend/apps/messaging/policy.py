from dataclasses import dataclass
from datetime import timedelta

from django.utils import timezone

from apps.integrations.models import Integration
from apps.organisations.models import Organisation
from .models import MessagingPolicy, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    code: str
    reason: str
    requires_template: bool = False


def evaluate_outbound_message(
    *,
    integration_id,
    organisation_id,
    recipient_wa_id,
    purpose,
    message_type="text",
    message_text="",
    template_name=None,
    template_language="en",
    now=None,
):
    """Central fail-closed policy decision; this function does not send messages."""
    now = now or timezone.now()
    try:
        integration = Integration.objects.select_related("organisation").get(
            pk=integration_id, organisation_id=organisation_id
        )
        organisation = Organisation.objects.get(pk=organisation_id)
    except (Integration.DoesNotExist, Organisation.DoesNotExist, ValueError, TypeError):
        return PolicyDecision(False, "integration_scope_invalid", "The integration does not belong to this organisation.")

    if integration.provider != "meta_whatsapp" or integration.status != Integration.Status.ACTIVE:
        return PolicyDecision(False, "integration_unavailable", "An active Meta WhatsApp integration is required.")
    if organisation.status != Organisation.Status.ACTIVE:
        return PolicyDecision(False, "organisation_inactive", "The organisation is not active.")

    policy, _ = MessagingPolicy.objects.get_or_create(organisation=organisation)
    if not policy.enabled:
        return PolicyDecision(False, "messaging_disabled", "Messaging is disabled by organisation policy.")
    if purpose not in WhatsAppConsent.Purpose.values:
        return PolicyDecision(False, "invalid_purpose", "A recognised messaging purpose is required.")
    if purpose == WhatsAppConsent.Purpose.MARKETING and not policy.allow_marketing:
        return PolicyDecision(False, "marketing_disabled", "Marketing messages are disabled by organisation policy.")
    if message_type not in {"text", "template"}:
        return PolicyDecision(False, "unsupported_message_type", "Only text and approved template messages are supported.")
    if message_type == "text":
        if not isinstance(message_text, str) or not message_text.strip():
            return PolicyDecision(False, "message_empty", "Text messages must not be empty.")
        if len(message_text) > policy.max_message_length:
            return PolicyDecision(False, "message_too_long", "The message exceeds the organisation's configured limit.")

    contact = WhatsAppContact.objects.filter(
        organisation=organisation, integration=integration, wa_id=recipient_wa_id
    ).first()
    if contact is None:
        return PolicyDecision(False, "contact_unknown", "The recipient is not registered as a contact for this integration.")

    if policy.require_opt_in:
        consent = WhatsAppConsent.objects.filter(
            contact=contact, purpose=purpose, status=WhatsAppConsent.Status.GRANTED
        ).first()
        if consent is None:
            return PolicyDecision(False, "consent_missing", "Recorded opt-in consent for this purpose is required.")

    within_window = bool(
        contact.last_inbound_at and contact.last_inbound_at >= now - timedelta(hours=24)
    )
    if message_type == "text":
        if policy.enforce_24_hour_window and not within_window:
            if policy.require_approved_template_outside_window:
                return PolicyDecision(
                    False, "template_required", "Outside the customer service window, an approved template is required.",
                    requires_template=True,
                )
        if within_window and not policy.allow_freeform_inside_window:
            return PolicyDecision(False, "freeform_disabled", "Free-form messages are disabled by organisation policy.")

    if message_type == "template":
        if not template_name:
            return PolicyDecision(False, "template_name_required", "A template name is required.")
        template = WhatsAppTemplate.objects.filter(
            organisation=organisation,
            integration=integration,
            name=template_name,
            language=template_language,
            status=WhatsAppTemplate.Status.APPROVED,
        ).first()
        if template is None:
            return PolicyDecision(False, "template_not_approved", "The selected template is not recorded as approved.")
        expected_categories = {
            WhatsAppConsent.Purpose.MARKETING: WhatsAppTemplate.Category.MARKETING,
            WhatsAppConsent.Purpose.UTILITY: WhatsAppTemplate.Category.UTILITY,
            WhatsAppConsent.Purpose.AUTHENTICATION: WhatsAppTemplate.Category.AUTHENTICATION,
            WhatsAppConsent.Purpose.SERVICE: WhatsAppTemplate.Category.UTILITY,
        }
        if template.category != expected_categories[purpose] or template.approved_at is None:
            return PolicyDecision(False, "template_category_mismatch", "The approved template category does not match the message purpose or approval record.")

    return PolicyDecision(True, "allowed", "The message satisfies the configured policy.")
