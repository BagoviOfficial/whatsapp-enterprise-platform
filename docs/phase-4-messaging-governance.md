# Phase 4 — Messaging governance and webhook ingestion

## Implemented controls

- Organisation-level messaging policy is disabled by default.
- Opt-in is required by default and is recorded per contact and purpose.
- Marketing messages are disabled by default.
- The customer service window is measured from the most recent inbound customer message (24 hours).
- Outside that window, text messages are blocked when approved templates are required.
- Templates are scoped to both organisation and WhatsApp integration and must have an approved status.
- Message length is bounded by organisation policy (maximum 4096 characters).
- Consent grant and revocation are auditable and require an evidence reference and source.
- Exact inbound opt-out keywords (STOP, UNSUBSCRIBE, CANCEL, END, QUIT) revoke all currently granted purposes for that contact.
- The Meta webhook endpoint verifies X-Hub-Signature-256 using the integration's encrypted app secret.
- The webhook challenge uses the encrypted per-integration verification token.
- Webhook payloads are size-limited, checked against the configured Phone Number ID, and processed idempotently.
- Inbound message bodies are inspected in memory for opt-out commands but are not persisted in the webhook event table.
- Webhook records retain event identifiers, timestamps, a SHA-256 payload digest and minimal routing metadata, not the raw payload.

## API

All management endpoints require JWT authentication and the messaging.policy.manage organisation capability.

- GET /api/messaging/policy/?organisation_id=<uuid>
- PATCH /api/messaging/policy/ with organisation_id and permitted policy fields
- POST /api/messaging/consents/ to record consent for a known contact
- POST /api/messaging/consents/<id>/revoke/ with organisation_id
- POST /api/messaging/templates/ to register a template as pending; only Meta approval synchronisation should mark it approved

Public Meta callback:

- GET /api/webhooks/meta/<integration-uuid>/ — Meta subscription challenge.
- POST /api/webhooks/meta/<integration-uuid>/ — signed event delivery.

The integration credential vault must contain app_secret, webhook_verify_token and phone_number_id in addition to the access token. The callback is organisation-scoped; platform-wide integrations are deliberately not accepted for this endpoint because they do not identify a tenant safely.

## Policy evaluation

Use apps.messaging.policy.evaluate_outbound_message() before any future send operation. It returns a structured allow/deny decision and never sends a message. No public outbound endpoint has been added in this phase.

## Still required before production

- Synchronise template approval state with Meta rather than relying on manual status changes.
- Add persistent outbound message records, idempotency keys, delivery-state transitions and bounded retries.
- Add Redis-backed per-organisation and per-phone-number rate limits and spend controls.
- Add verified Meta webhook IP/edge protections, operational monitoring, alerting and dead-letter handling.
- Define retention, export and erasure workflows for contact and consent records.
- Implement an authenticated operator interface for policy and consent management.
- Complete security review and deployment validation.
