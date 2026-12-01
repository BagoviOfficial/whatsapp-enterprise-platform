# BAGOVI Enterprise WhatsApp Platform

An extensible, multi-organisation communications and automation platform built by **BAGOVI TECHNOLOGIES**.

> **Status:** Phase 2 identity and organisation foundations are verified. Phase 3 includes the integration registry, encrypted credential vault, server-side execution boundary, Meta WhatsApp and OpenAI-compatible adapters, and an administrator integration control centre. Outbound text orchestration is implemented as a controlled beta foundation. Template synchronisation, email delivery, MFA, retention automation, full operator UI and production hardening remain outstanding.

## Product direction

The platform is designed around the official **Meta WhatsApp Cloud API**. It will provide a secure operator workspace for managing WhatsApp business accounts, contacts, conversations, approved message templates, consent, campaigns, automation and AI-assisted responses.

The system is not intended to be a single-purpose chatbot. Integrations and organisation-specific behaviour must remain configurable and replaceable.

## Technology

- **Backend:** Python, Django 5.2 and Django REST Framework
- **Database:** PostgreSQL
- **Background processing and cache:** Celery and Redis
- **Frontend:** React 19 and TypeScript
- **Authentication:** Short-lived JWT access tokens and rotating refresh tokens
- **Messaging:** Meta WhatsApp Cloud API (official API only)
- **Development:** Docker Compose

## Implemented foundation

- Modular Django apps for accounts, organisations, audit, integrations and messaging.
- Provider-agnostic integration registry with platform and organisation scopes.
- AES-256-GCM encrypted credential storage, versioned keyring and per-integration key rotation.
- Secret-free credential API responses, audit events and plaintext-secret field guardrails.
- UUID-based, email-authenticated custom user model.
- Platform superuser separation from organisation membership roles.
- Organisation records and owner/admin/supervisor/agent/analyst membership roles.
- Tenant-scoped organisation listing and detail access.
- Organisation creation with atomic owner membership creation.
- Single-use, 72-hour invitation tokens stored as SHA-256 digests.
- Central audit event service and read-only Django admin view.
- React administrator control centre for sign-in, scoped integration management, status changes and encrypted credential submission.
- Server-side execution service enforcing tenant scope, active status, provider identity and credential availability.
- Official Meta WhatsApp Cloud API outbound text adapter (provider operation only; no public send endpoint).
- HTTPS-only OpenAI-compatible chat-completions adapter.
- Central organisation messaging policy, purpose-specific consent records, approved-template registry and 24-hour customer service window checks.
- Signed Meta webhook verification, payload validation, tenant binding, idempotent event ingestion and inbound-body minimisation (inbound message bodies are not persisted).\n- Durable outbound text queue with tenant-scoped idempotency, policy re-check immediately before dispatch, Redis rate limiting, bounded retries and Celery recovery sweep.\n- Delivery status reconciliation from Meta webhooks and read-only outbound operations listing.
- PostgreSQL/Redis/Celery development services.

## Phase 2 API

All paths are prefixed with /api.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | /auth/register/ | Create an inactive pending account |
| POST | /auth/token/ | Obtain JWT tokens using email and password |
| POST | /auth/token/refresh/ | Rotate a refresh token and obtain a new access token |
| POST | /auth/token/blacklist/ | Blacklist a refresh token |
| GET | /auth/me/ | Retrieve the authenticated user's profile |
| GET / POST | /organisations/ | List accessible organisations / create an organisation |
| GET | /organisations/{id}/ | Retrieve an accessible organisation |
| GET | /organisations/{id}/members/ | List active members (owner/admin or platform superuser) |
| POST | /organisations/{id}/invitations/ | Issue a member invitation (owner/admin or platform superuser) |
| POST | /organisations/invitations/accept/ | Accept an invitation and activate/create the invited account |

Protected endpoints require an Authorization header with a Bearer access token. The invitation acceptance endpoint requires a valid invitation token; new or inactive users provide a password, while an existing active user must authenticate as the invited account.

The invitation endpoint returns the raw token once for a trusted delivery service to email. Email delivery is not yet configured. Public registration creates inactive accounts; invitation acceptance is the implemented activation path.

## Phase 3 integration registry and vault

Integration registry and credential-management routes are prefixed with `/api/integrations/`. See [Phase 3 vault operations](docs/phase-3-integration-vault.md) for API usage, environment key provisioning, rotation and security boundaries. See [execution service and provider adapters](docs/phase-3-execution-and-providers.md) for internal execution contracts and adapter requirements.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /integrations/?organisation_id={uuid} | List integrations in an organisation |
| POST | /integrations/ | Create an organisation integration |
| GET | /integrations/?scope=platform | List platform integrations (Super Administrator only) |
| POST | /integrations/ | Create a platform integration with scope=platform |
| GET / PATCH | /integrations/{id}/ | Read or update integration metadata |
| PUT / DELETE | /integrations/{id}/credentials/ | Store/replace or delete encrypted credentials |
| POST | /integrations/{id}/credentials/rotate/ | Re-encrypt credentials using the active key |

The registry's `config` field is for non-secret settings only. Credential material belongs in the encrypted credentials endpoint. Encryption keys must be injected from deployment secrets management and must never be committed to the repository or stored in PostgreSQL.

## Phase 4 messaging governance

See [Phase 4 messaging governance](docs/phase-4-messaging-governance.md) for the policy engine, consent records, approved-template registry and signed webhook processing.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET / PATCH | /messaging/policy/ | Read or update organisation messaging policy |
| POST | /messaging/consents/ | Record purpose-specific consent with evidence |
| POST | /messaging/consents/{id}/revoke/ | Revoke consent |
| POST | /messaging/templates/ | Register a template as pending Meta approval |
| GET / POST | /webhooks/meta/{integration-uuid}/ | Verify Meta callback or ingest signed webhook events |

Webhook callbacks are public but require Meta challenge verification or a valid HMAC signature. Management endpoints require JWT authentication and the messaging.policy.manage capability. Outbound enqueueing requires JWT authentication, messaging.send capability, recorded purpose-specific consent and an enabled organisation policy. The enqueue endpoint returns an opaque message ID; the message body is not returned in operations listings.


## Phase 5 outbound orchestration

See [Phase 5 orchestration and delivery controls](docs/phase-5-messaging-orchestration.md) for retry, state, recovery and release-gate details.

The outbound text API is available at `POST /api/messaging/messages/`. Supply `organisation_id`, `integration_id`, `recipient_wa_id`, `purpose`, `body` and a client-generated `idempotency_key`. Requests are rejected unless the recipient is a known contact, the organisation policy allows the message, the required consent exists, the integration is active and the Redis-backed organisation/integration rate limit is available.

The Celery worker re-evaluates policy immediately before the Meta Cloud API call. Task messages contain only the persisted outbound-message UUID; credentials are resolved inside the worker through the integration execution boundary. Transient provider failures receive bounded exponential retries; permanent errors become failed records. Celery beat periodically recovers queued work and stale processing leases.

Use `GET /api/messaging/messages/?organisation_id={uuid}` to inspect the latest 100 message records, optionally filtered by status. The response deliberately omits message bodies and credentials. Meta delivery webhooks reconcile accepted, delivered, read and failed states without downgrading terminal delivery states.

The current outbound implementation supports text messages only. Approved template registration exists, but authoritative Meta template synchronisation and template dispatch are not yet complete. Outbound message bodies are retained in PostgreSQL while needed for retries and delivery; define and enable an organisation-specific retention schedule before production use. Do not treat the platform as production-ready until template lifecycle, data retention/erasure, MFA, monitoring, load testing, backup restoration and independent security review are complete.

## Local development

1. Copy .env.example to .env and replace all local placeholder secrets.
2. Run docker compose up --build.
3. Verify migration state with `python manage.py makemigrations --check --dry-run`.
4. Apply the committed migrations with `python manage.py migrate --noinput`.
5. Run the backend suite with `python manage.py test`.

GitHub Actions currently verifies Django system checks, migration consistency, PostgreSQL migration application, backend tests and the React production build. Do not deploy this repository to production yet. Provider adapters are not yet exposed through an outbound messaging endpoint; policy evaluation and signed inbound webhook ingestion are implemented as backend foundations. See docs/security.md, docs/phase-2.md, docs/phase-3-integration-vault.md and docs/phase-3-execution-and-providers.md and docs/phase-4-messaging-governance.md for current controls and outstanding work.

## Security principles

1. Organisation IDs supplied by clients are selectors, never proof of access.
2. Every tenant-owned queryset must be scoped to the authenticated user's active membership.
3. Secrets must be encrypted at rest and never returned in plaintext by configuration APIs.
4. Webhook signatures, consent and messaging policies must be enforced centrally.
5. Administrative and security-sensitive operations must be auditable.
6. Automated tests, migrations, backups and recovery checks are release requirements.

Never commit real Meta access tokens, app secrets, webhook verification tokens, AI API keys, database passwords or production environment files.

---

**BAGOVI TECHNOLOGIES** | *Technically Speaking, Tactical Technology*
