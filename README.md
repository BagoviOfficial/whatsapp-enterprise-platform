# BAGOVI Enterprise WhatsApp Platform

A modular, multi-tenant communications and automation platform built by **BAGOVI TECHNOLOGIES**. Designed around Meta's official WhatsApp Business Platform Cloud API, with a provider-neutral integration layer, central messaging governance and durable asynchronous delivery.

> **Status: active development — not production-ready.** The repository contains the identity and tenant foundation, encrypted integration credential vault, messaging governance, signed Meta webhook processing and durable outbound text orchestration. Remaining release gates include authoritative template synchronisation and dispatch, retention/export/erasure workflows, MFA and secure Super Administrator provisioning, operational alerting and operator tooling, and production hardening. See the phase documentation for the verified implementation boundary.

**Repository:** https://github.com/BagoviOfficial/whatsapp-enterprise-platform  
**Maintainer:** BAGOVI TECHNOLOGIES  
**Principle:** security, tenant isolation and consent enforcement are platform responsibilities, not optional features of individual integrations.

## Contents

- [Product overview](#product-overview)
- [Current capabilities](#current-capabilities)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository layout](#repository-layout)
- [Local development](#local-development)
- [Configuration](#configuration)
- [Database and migrations](#database-and-migrations)
- [API overview](#api-overview)
- [Messaging lifecycle](#messaging-lifecycle)
- [Security and privacy](#security-and-privacy)
- [Testing and quality gates](#testing-and-quality-gates)
- [Deployment guidance](#deployment-guidance)
- [Operations and recovery](#operations-and-recovery)
- [Development standards](#development-standards)
- [Roadmap and release gates](#roadmap-and-release-gates)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Licence](#licence)

## Product overview

The platform is intended for organisations that need a controlled workspace for business messaging, customer communication and workflow automation. It is not a single-purpose chatbot or an uncontrolled bulk-messaging utility.

The target product direction includes multi-organisation workspaces, role-based access, official WhatsApp connectivity, contacts and consent evidence, approved templates, durable delivery, operator tooling, and configurable AI and service-provider integrations. These are product goals, not a claim that every feature is implemented today.

## Current capabilities

### Implemented foundations

- Custom UUID-based user model with email-based authentication.
- Organisation and membership model with role/capability-based access.
- Separation between platform Super Administrators and organisation roles.
- Tenant-scoped organisation access and member invitations.
- Single-use invitation tokens stored as SHA-256 digests, with a 72-hour expiry.
- Central audit event service and read-only audit administration.
- Integration registry supporting platform and organisation scopes.
- AES-256-GCM authenticated encryption for integration credentials, with versioned keys and rotation support.
- Credential APIs that do not return stored secrets or ciphertext.
- Server-side provider execution boundary that resolves credentials within the backend.
- Organisation messaging policies, purpose-specific consent and opt-out handling.
- Signed Meta webhook verification and tenant-bound event ingestion.
- Durable outbound text records with tenant-scoped idempotency.
- Redis-backed organisation/integration rate limiting that fails closed when Redis is unavailable.
- Celery worker dispatch with policy re-evaluation immediately before provider execution.
- Bounded retries and scheduled recovery of queued or stale processing messages.
- Meta delivery-status reconciliation and an operations API that excludes message bodies.
- Docker Compose development services for PostgreSQL, Redis, Django, Celery worker and Celery Beat.

### Current limitations

- Outbound dispatch currently supports text messages; approved-template dispatch is not complete.
- Template registration does not replace authoritative approval synchronisation from Meta.
- Outbound message bodies are retained in PostgreSQL for asynchronous delivery and retries. Automated retention, export and erasure workflows remain release requirements.
- MFA and secure first-time Super Administrator provisioning remain release requirements.
- A complete production operator dashboard, alerting pipeline and audited dead-letter replay workflow remain outstanding.
- Docker Compose is a development setup. Its Django development server and source bind mounts are not a production deployment configuration.
- Live provider contract tests, realistic load tests, backup restoration exercises and independent security/privacy review are required before production use.

Do not infer production readiness from a successful build or passing unit tests.

## Architecture

The system follows a modular Django architecture with a React client and separate asynchronous workers.

```text
                    +---------------------------+
                    |       React client        |
                    |     Operator / admin      |
                    +-------------+-------------+
                                  |
                             HTTPS / JSON
                                  |
                    +-------------v-------------+
                    |        Django API         |
                    | Auth / RBAC / Tenant      |
                    | Messaging governance      |
                    +---+-------------------+---+
                        |                   |
                 +------v------+    +-------v----------+
                 | PostgreSQL  |    | Integration vault|
                 | Durable     |    | AES-GCM secrets  |
                 | application |    | server-side only |
                 | state       |    +-------+----------+
                 +------+------+            |
                        |             Provider execution
                 +------v-------------------v------+
                 |              Redis              |
                 | Celery broker / rate limiting    |
                 +----------------+-----------------+
                                  |
                           Celery workers
                                  |
                           Provider adapters
                                  |
                        Meta WhatsApp Cloud API
                                  |
                           Signed webhooks
                                  |
                            Django API
```

### Architectural boundaries

1. **API:** validates input, authenticates callers and applies capability checks. A client-supplied organisation ID is never proof of access.
2. **Domain services:** enforce tenant scope, consent, messaging policy and lifecycle transitions centrally.
3. **Persistence:** PostgreSQL is the durable source of truth for business records and message state.
4. **Credential vault:** stores authenticated ciphertext. Plaintext credentials are resolved only inside trusted backend execution paths.
5. **Queue and workers:** task arguments should contain opaque record identifiers, not secrets, message bodies or unnecessary personal data.
6. **Provider adapters:** isolate provider-specific HTTP details behind stable internal interfaces.
7. **Frontend:** presents permitted operations; it is not a security boundary and must never receive provider secrets.

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Python, Django 5.2 |
| API | Django REST Framework |
| Authentication | JWT using Simple JWT |
| Database | PostgreSQL 17 (Docker development image) |
| Queue and cache | Redis 7 |
| Background jobs | Celery 5 and Celery Beat |
| Credential encryption | Python Cryptography, AES-256-GCM |
| Frontend | React 19, TypeScript, Vite |
| Local orchestration | Docker Compose |
| Production application server | Gunicorn dependency available; production configuration still required |
| Messaging provider | Meta WhatsApp Business Platform Cloud API |

Dependency ranges are defined in backend/requirements.txt and frontend/package.json. Review and pin dependency versions through the dependency-management process before production releases.

## Repository layout

```text
.
├── backend/                 # Django project, API and domain applications
│   ├── config/              # Django settings, URL routing and Celery configuration
│   ├── apps/                # Modular domain applications
│   └── requirements.txt     # Python dependencies
├── frontend/                # React + TypeScript application
├── docs/                    # Architecture, phase and security documentation
├── docker-compose.yml       # Local development services
├── .env.example             # Local configuration template
└── README.md
```

The exact application modules and files may evolve. The source tree is authoritative when adding or changing modules.

## Local development

### Prerequisites

- Git
- Docker Engine and Docker Compose plugin
- Node.js and npm (for running the frontend independently)
- Python compatible with the backend dependency set (for running Django independently)
- Meta developer application and WhatsApp Business test assets when testing provider integration

### 1. Clone the repository

```bash
git clone https://github.com/BagoviOfficial/whatsapp-enterprise-platform.git
cd whatsapp-enterprise-platform
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit .env and replace every placeholder with a unique local development value. Never reuse production credentials locally.

### 3. Start backend services

```bash
docker compose up --build
```

Compose starts PostgreSQL, Redis, the Django development server, a Celery worker and Celery Beat. The backend container currently applies committed migrations during startup.

### 4. Check migrations and run tests

In a separate terminal:

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --check
docker compose exec backend python manage.py test
```

Do not generate migrations automatically in production. Create, review, commit and test schema migrations as part of a normal code change.

### 5. Run the frontend

```bash
cd frontend
npm install
npm run dev
```

Build verification:

```bash
npm run build
```

### 6. Shut down

```bash
docker compose down
```

To remove local database and Redis volumes as well (destructive; all persisted local data is deleted):

```bash
docker compose down --volumes
```

## Configuration

The committed .env.example documents baseline local settings.

| Variable | Purpose | Guidance |
|---|---|---|
| DJANGO_DEBUG | Django debug mode | true only locally; false in production |
| DJANGO_SECRET_KEY | Django signing key | Unique high-entropy value from a secrets manager |
| DJANGO_ALLOWED_HOSTS | Permitted HTTP hosts | Explicit production host list; no wildcard |
| POSTGRES_DB | Database name | Dedicated database per environment |
| POSTGRES_USER | Database role | Least-privilege application role |
| POSTGRES_PASSWORD | Database password | Strong unique secret; never commit |
| POSTGRES_HOST / POSTGRES_PORT | Database connection | Private network endpoint |
| REDIS_URL | Redis connection | Restrict access; use authentication/TLS where supported |
| CELERY_BROKER_URL | Celery broker | Private and authenticated |
| CELERY_RESULT_BACKEND | Celery result storage | Apply retention and access controls |
| CORS_ALLOWED_ORIGINS | Browser origins allowed by CORS | Exact trusted frontend origins only |
| CSRF_TRUSTED_ORIGINS | Trusted CSRF origins | Exact HTTPS origins in production |
| TIME_ZONE | Application time zone | Example defaults to Africa/Nairobi |

The integration vault additionally requires INTEGRATION_CREDENTIAL_ACTIVE_KEY and INTEGRATION_CREDENTIAL_KEYS_JSON. See the [Phase 3 vault guide](docs/phase-3-integration-vault.md) for key generation, provisioning and rotation. Keep old key versions until all ciphertext encrypted with them has been rotated and verified. Loss of a key can make its credentials unrecoverable.

The outbound rate limit can be configured with OUTBOUND_MESSAGES_PER_ORG_PER_MINUTE; the documented default is 60. Confirm the effective setting in application configuration before relying on it.

Do not put credentials in React environment variables, source files, Docker build arguments, issue descriptions, screenshots or logs.

## Database and migrations

PostgreSQL is the durable application store. Redis supports broker, cache and rate-limit functions; it is not the authoritative store for business records.

Guidelines:

- Commit each Django migration with the model change that requires it.
- Review generated SQL and migration dependencies for destructive or locking operations.
- Prefer additive schema changes, followed by separately deployable backfills and later constraint enforcement for large production tables.
- Use transactions for multi-record domain operations that must succeed or fail together.
- Add database constraints for invariants that must hold under concurrent requests, including idempotency.
- Index common tenant-scoped filters and ordering fields; verify query plans with representative data.
- Never use production data in development or tests unless explicitly anonymised and approved.
- Back up PostgreSQL and test restoration; an untested backup is not a verified recovery plan.

## API overview

All API routes are prefixed with /api/. Protected endpoints require a valid access token:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
```

### Identity and organisations

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/auth/register/ | Create an account (activation rules apply) |
| POST | /api/auth/token/ | Obtain JWT tokens |
| POST | /api/auth/token/refresh/ | Rotate a refresh token |
| POST | /api/auth/token/blacklist/ | Blacklist a refresh token |
| GET | /api/auth/me/ | Retrieve authenticated profile |
| GET / POST | /api/organisations/ | List accessible organisations / create organisation |
| GET | /api/organisations/{id}/ | Retrieve an accessible organisation |
| GET | /api/organisations/{id}/members/ | List permitted organisation members |
| POST | /api/organisations/{id}/invitations/ | Issue a member invitation |
| POST | /api/organisations/invitations/accept/ | Accept a valid invitation |

Public registration creates inactive accounts. Invitation acceptance is the implemented activation path; email delivery must be configured separately.

### Integrations and credentials

Integration routes are prefixed with /api/integrations/.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/integrations/?organisation_id={uuid} | List organisation integrations |
| POST | /api/integrations/ | Create an organisation integration |
| GET | /api/integrations/?scope=platform | List platform integrations (Super Administrator only) |
| GET / PATCH | /api/integrations/{id}/ | Read or update integration metadata |
| PUT / DELETE | /api/integrations/{id}/credentials/ | Store/replace or delete encrypted credentials |
| POST | /api/integrations/{id}/credentials/rotate/ | Re-encrypt credentials using active key |

The registry config field is for non-secret configuration only. Credential material must use the credential endpoint and server-side execution boundary.

### Messaging governance and webhooks

See [Phase 4 messaging governance](docs/phase-4-messaging-governance.md).

| Method | Endpoint | Purpose |
|---|---|---|
| GET / PATCH | /api/messaging/policy/ | Read or update organisation messaging policy |
| POST | /api/messaging/consents/ | Record purpose-specific consent evidence |
| POST | /api/messaging/consents/{id}/revoke/ | Revoke consent |
| POST | /api/messaging/templates/ | Register a template as pending approval |
| GET / POST | /api/webhooks/meta/{integration-uuid}/ | Verify Meta callback or ingest signed webhook events |

Webhook endpoints are public provider callbacks and must validate the relevant challenge or signature. Do not weaken signature verification for local testing; use provider test tooling or isolated test fixtures.

### Outbound messaging

See [Phase 5 messaging orchestration](docs/phase-5-messaging-orchestration.md).

POST /api/messaging/messages/ accepts an organisation, integration, known recipient, purpose, message body and client-generated idempotency key. The request must pass authentication, capability, tenant, contact, policy, consent and rate-limit checks.

GET /api/messaging/messages/?organisation_id={uuid} returns a bounded operations listing, optionally filtered by status. Message bodies and provider credentials are excluded.

The worker reloads the durable message record and re-evaluates policy immediately before provider dispatch. Provider acceptance is not equivalent to confirmed delivery; delivery status is reconciled from provider webhooks.

For exact request schemas, response formats and state transitions, consult the relevant phase guide and current serializers/views. Source code is authoritative if this summary and implementation differ.

## Messaging lifecycle

1. An authenticated user submits a send request for an organisation they may access.
2. The API verifies capability, integration scope, contact ownership, consent, purpose and current messaging policy.
3. A durable outbound record is created using a tenant-scoped idempotency key.
4. A Celery task is queued with only the opaque message identifier.
5. A worker claims the record, resolves integration credentials server-side and re-evaluates policy.
6. The provider adapter submits the request to Meta.
7. Provider webhooks reconcile accepted, delivered, read or failed delivery states.
8. Operations users inspect status metadata without receiving message bodies or credentials.

Policy is checked at enqueue time and again at dispatch time. This protects against consent revocation or policy changes between the original request and delivery.

## Security and privacy

Security controls must be applied consistently across API views, background tasks, provider adapters, admin interfaces and management commands.

### Authentication and authorisation

- Enforce authentication on every non-public API endpoint.
- Use capability checks for actions; do not rely on frontend visibility or broad role names.
- Separate platform Super Administrator privileges from organisation roles.
- Scope every tenant-owned query to active organisation membership.
- Validate object ownership on nested resources and related identifiers.
- Apply rate limits to authentication, invitation, webhook and high-cost operations.
- MFA and secure Super Administrator bootstrap are outstanding release gates; do not represent them as implemented.

### Tenant isolation

- A client-supplied organisation_id is a selector, not an authorisation grant.
- Resolve active membership before accessing organisation-owned data.
- Include tenant identity in database constraints and idempotency scopes where applicable.
- Test cross-tenant read, update, delete, list and background-task access.
- Ensure logs, exports, caches and task results cannot leak data between tenants.

### Credential handling

- Use the integration vault for provider secrets.
- Keep encryption keys outside the database and source control.
- Use authenticated encryption and unique nonces; do not implement custom cryptography.
- Restrict plaintext credential access to the server-side execution boundary.
- Never return plaintext secrets or ciphertext through ordinary API responses.
- Redact credentials, authorisation headers, webhook secrets and tokens from logs and exceptions.
- Rotate keys through the documented versioned keyring process.

### WhatsApp consent and policy

- Record consent by purpose with evidence and timestamps.
- Honour opt-outs promptly and prevent future sends for revoked purposes.
- Apply Meta's applicable customer-service window and template rules.
- Send only to contacts and for purposes permitted by policy and consent.
- Use Meta-approved templates when required; approval must come from trusted provider evidence, not an arbitrary local status change.
- Respect Meta policies, applicable law and recipient communication preferences.

### Webhooks and asynchronous processing

- Verify provider signatures against the unmodified request body.
- Bind webhook events to the correct integration and tenant.
- Enforce request size limits and idempotent event processing.
- Do not persist unnecessary raw webhook payloads or message content.
- Use opaque identifiers in queue task arguments.
- Bound retries and prevent duplicate side effects.
- Treat Redis as an operational dependency; fail closed where the business control requires it.
- Monitor queue age, worker health, retry exhaustion and webhook processing failures.

### Personal data and audit

- Collect only data needed for a defined business purpose.
- Document lawful basis, purpose, access and retention before onboarding real customer data.
- Restrict access to exports and audit records.
- Avoid placing message bodies, phone numbers, access tokens or personal data in application logs.
- Define retention and erasure procedures before production; automated workflows are not yet complete.
- Assess obligations under the Kenya Data Protection Act and other applicable jurisdictions with qualified privacy advice.

## Testing and quality gates

The CI pipeline is intended to validate Django system checks, migration consistency, PostgreSQL migration application, backend tests and the React production build.

Run relevant checks locally:

```bash
# Backend checks
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test

# Frontend checks
cd frontend
npm ci
npm run build
```

Every meaningful change should test successful behaviour, invalid input, permission denial, cross-tenant access, concurrency/idempotency, retries/recovery, secret exposure and migration compatibility. Provider tests should use Meta test assets or controlled mocks. Automated tests must never message real customers.

## Deployment guidance

**The committed Docker Compose file is for local development, not production.** It currently uses Django's development server, mounts source code into containers and exposes the backend port. Do not expose this configuration directly to the public internet.

A production deployment should use:

- A supported production WSGI server such as Gunicorn behind a TLS-terminating reverse proxy or managed ingress.
- Separate backend, Celery worker and Celery Beat processes with health checks and restart policies.
- Managed or hardened PostgreSQL with private networking, encryption at rest, restricted roles and tested backups.
- Private Redis with authentication, TLS where available, persistence appropriate to its role and capacity monitoring.
- A secrets manager for Django, database, provider and encryption key material.
- HTTPS, secure cookies where applicable, trusted-host validation, strict CORS/CSRF origins and correct proxy configuration.
- Non-root containers, minimal runtime images, pinned dependencies and regular vulnerability scanning.
- Centralised structured logs, metrics, error reporting and alerting with sensitive-data redaction.
- A documented release, rollback, migration and disaster-recovery procedure.

### Suggested release sequence

1. Build and test immutable application images in CI.
2. Scan dependencies and container images; review findings.
3. Back up the database and verify the backup is usable.
4. Apply backward-compatible migrations as a controlled release step.
5. Deploy API, worker and scheduler using the same application version.
6. Run health checks and a provider test using non-customer test assets.
7. Monitor error rates, queue depth, webhook lag and delivery failures.
8. Roll back application code if required; plan database recovery separately for irreversible schema/data changes.

Do not run multiple Celery Beat schedulers for the same schedule unless tasks are explicitly designed for distributed duplicate execution.

## Operations and recovery

Implement and verify these controls before production:

- Liveness and readiness checks for API, database, Redis and workers.
- Alerts for webhook verification spikes, processing lag and provider errors.
- Queue-age and retry-exhaustion monitoring.
- An audited dead-letter inspection and replay workflow.
- Credential rotation and provider-token revocation procedures.
- PostgreSQL backup schedules, retention and routine restore exercises.
- Redis recovery expectations and a clear statement of which data is ephemeral.
- Incident response for suspected credential exposure, tenant data exposure and unauthorised messaging.
- Privacy request handling for access, export, correction and erasure.

A replay operation must re-check tenant scope, current consent and messaging policy. It must not blindly resend a previously failed message.

## Development standards

### Code organisation

- Keep Django apps focused on one domain responsibility.
- Put reusable business rules in domain services rather than duplicating them in views, serializers or Celery tasks.
- Keep provider-specific HTTP handling inside adapters.
- Keep API serializers explicit about accepted and returned fields.
- Keep frontend components presentational where possible; enforce permissions on the backend.
- Avoid circular app dependencies and implicit cross-domain model updates.

### API design

- Use explicit request validation and stable response schemas.
- Use consistent HTTP status codes and safe error messages.
- Do not expose internal exception traces to API clients.
- Make state-changing operations auditable.
- Use idempotency for externally retried operations.
- Paginate large result sets and apply tenant filters before pagination.
- Version breaking API changes deliberately.

### Background jobs

- Make tasks idempotent or protect side effects with durable deduplication.
- Pass database identifiers rather than full model objects or secrets.
- Set bounded timeouts and retry policies.
- Distinguish transient failures from permanent provider rejections.
- Record safe operational metadata sufficient for diagnosis.
- Re-check authorisation-sensitive business policy at the point of action.

### Git and pull requests

- Create focused feature branches from the latest main.
- Keep pull requests scoped and explain security impact.
- Include migrations, tests and documentation with implementation.
- Do not commit secrets, local databases, build artefacts or environment files.
- Require CI to pass and review security-sensitive changes before merge.
- Do not merge a pull request solely because it has no conflicts.

## Roadmap and release gates

| Workstream | Target outcome | Status |
|---|---|---|
| Identity and tenant foundation | Authentication, organisations, membership and invitations | Implemented foundation |
| Integration registry and vault | Tenant-aware integrations and encrypted credentials | Implemented foundation |
| Messaging governance | Consent, policy enforcement and signed webhooks | Implemented foundation |
| Messaging orchestration | Durable text delivery, retries and status reconciliation | Implemented foundation |
| Meta template lifecycle | Provider-authoritative template sync and approved-template dispatch | Outstanding |
| Privacy lifecycle | Retention, export and auditable erasure | Outstanding |
| Privileged account security | MFA and secure Super Administrator provisioning | Outstanding |
| Operations | Monitoring, alerting and dead-letter management | Outstanding |
| Operator experience | Complete tenant-scoped React operations dashboard | Outstanding |
| Production readiness | Deployment hardening, load/contract tests, restore exercise and independent review | Outstanding |

This roadmap is a statement of scope, not a claim of completion. Update it only when implementation and verification evidence are available.

## Documentation

| Document | Description |
|---|---|
| [Phase 3 — Integration vault](docs/phase-3-integration-vault.md) | Credential encryption, key provisioning and rotation |
| [Phase 3 — Execution and providers](docs/phase-3-execution-and-providers.md) | Server-side execution boundary and provider adapter requirements |
| [Phase 4 — Messaging governance](docs/phase-4-messaging-governance.md) | Consent, policy evaluation, templates and Meta webhooks |
| [Phase 5 — Messaging orchestration](docs/phase-5-messaging-orchestration.md) | Durable outbound queue, worker lifecycle, retries and delivery status |
| [Security controls](docs/security.md) | Identity, tenant isolation, audit and security notes |
| [Phase 2](docs/phase-2.md) | Identity and organisation foundation |

If a linked document is absent from a particular checkout, consult docs/ and the current source tree for the maintained equivalent.

## Contributing

Contributions should preserve the platform's security and multi-tenant design. Before opening a pull request:

1. Read the relevant architecture and phase documentation.
2. Confirm the change does not bypass tenant isolation, capability checks, consent or the credential vault.
3. Add or update tests, migrations and documentation.
4. Run backend checks, backend tests and the frontend production build.
5. Explain operational impact, new configuration and rollback considerations.
6. Never include real credentials or customer data in the change.

For security-sensitive findings, avoid publishing exploitable details in public issues. Coordinate disclosure privately with project maintainers.

## Licence

No open-source licence is declared in this repository unless a separate LICENSE file states otherwise. All rights are reserved by the respective rights holder. Obtain permission before copying, distributing or using this software beyond the rights granted by applicable law.

---

**BAGOVI TECHNOLOGIES**  
*Technically Speaking, Tactical Technology*
