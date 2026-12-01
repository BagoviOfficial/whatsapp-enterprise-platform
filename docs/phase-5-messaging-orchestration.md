# Phase 5 — Messaging orchestration and delivery

## Scope

This phase introduces durable outbound text orchestration. It does not claim full campaign, template or conversation functionality.

## Enqueue contract

`POST /api/messaging/messages/` accepts:

- `organisation_id`
- `integration_id`
- `recipient_wa_id` (international digits only)
- `purpose` (`service`, `utility`, `marketing`, or `authentication`)
- `body`
- `idempotency_key` (8–128 safe characters)

The caller must be authenticated and hold the `messaging.send` capability in the selected organisation. The service resolves the contact within the same organisation and integration, evaluates the central messaging policy, checks consent and marketing restrictions, and enforces a Redis-backed per-organisation/integration fixed-window quota. If Redis is unavailable, enqueueing fails closed. The unique database constraint is the final idempotency guard.

The response contains only the opaque message ID, status, creation timestamp and whether a record was newly created. Repeating the same key returns the existing record.

## Worker boundary

Celery task payloads contain only the outbound message UUID. The worker loads the message from PostgreSQL, claims it under a row lock, resolves integration credentials through `prepare_provider_execution`, and evaluates policy again immediately before sending. No credentials, body text or recipient number are included in Celery task arguments.

The provider adapter returns only the provider message identifier. HTTP response bodies and secrets are not propagated into task exceptions or logs. HTTP 408/425/429/5xx and network failures are retryable; other provider HTTP errors are treated as permanent. Retries are capped by `max_attempts` and use exponential backoff capped at 15 minutes.

Celery beat runs the recovery sweep once per minute. It redispatches due queued messages and stale processing leases. This is a recovery mechanism, not a substitute for monitoring the worker and broker.

## State model

- `queued`: persisted and waiting for execution or retry.
- `processing`: claimed by a worker.
- `accepted`: Meta accepted the send request; this is not proof of delivery.
- `delivered`: Meta reported delivery.
- `read`: Meta reported read.
- `failed`: permanent provider failure, exhausted retries, or a delivery failure.
- `cancelled`: policy was no longer satisfied at dispatch time.

Webhook reconciliation is monotonic: delivered/read states are not overwritten by later or duplicate lower-level statuses. Status events are idempotent per integration/event key.

## Operations API

`GET /api/messaging/messages/?organisation_id={uuid}` returns the latest 100 records, optionally filtered by status. The response excludes message bodies and credentials. Owner, administrator, supervisor, agent and analyst roles can inspect records according to the `messaging.view` capability; only roles with `messaging.send` can enqueue messages.

Failed messages remain as operational dead-letter records. They are not automatically requeued after permanent failure or retry exhaustion. A future operator workflow should provide explicit, audited replay after the underlying cause is resolved.

## Configuration

- `REDIS_URL`: Redis endpoint used by the enqueue rate limiter and Celery.
- `CELERY_BROKER_URL`: Celery broker.
- `CELERY_RESULT_BACKEND`: Celery result backend.
- `OUTBOUND_MESSAGES_PER_ORG_PER_MINUTE`: per-organisation/integration enqueue ceiling; defaults to 60.

Docker Compose now includes separate `worker` and `beat` services. Production deployments should run a production WSGI server, worker and beat as separate supervised processes.

## Data protection and limitations

Outbound message bodies are stored in PostgreSQL because a worker may need them after the API request has completed and during bounded retries. They are omitted from API listings and admin pages. This implementation does not yet provide automatic body purging, export or erasure workflows. Database encryption at rest, restricted database access, backups with retention controls and an approved retention period are required before production use.

Only text messages are dispatched. Template registration remains pending until a trusted Meta template synchronisation process records approval. The system does not yet implement campaigns, bulk audience selection, AI-generated outbound sends, delivery analytics dashboards or a complete operator UI.

## Release gates

Before production:

1. Implement Meta template status synchronisation and template send support.
2. Implement configurable retention, export and erasure, including outbound body purging.
3. Add MFA and secure platform Super Administrator bootstrap.
4. Add broker/worker/webhook health monitoring, alerting and a dead-letter operator workflow.
5. Add load tests, concurrency tests and provider contract tests against a Meta test account.
6. Verify backups and perform a restore exercise.
7. Complete an independent security and privacy review, including Kenya Data Protection Act obligations.
8. Configure production secrets, HTTPS, network restrictions, database encryption and least-privilege service accounts.
