# Platform Architecture

## 1. System context

The platform connects organisation users to the official Meta WhatsApp Cloud API. Meta sends inbound webhook events to the backend; the backend validates and records events, then dispatches processing to background workers. Outbound messages pass through policy checks before the provider adapter sends them.

React communicates with Django through authenticated, versioned REST APIs.

## 2. Domain modules

| Module | Responsibility |
| --- | --- |
| Accounts | User identity, authentication, roles and permissions |
| Organisations | Organisation records, memberships and tenant boundaries |
| Integrations | WhatsApp business accounts, AI provider settings and credential references |
| Contacts | Contact profiles, consent evidence and opt-out/suppression state |
| Messaging | Conversations, inbound/outbound messages and delivery lifecycle |
| Webhooks | Meta callback verification, signature checks, deduplication and event ingestion |
| Automation | Trigger/rule definitions and asynchronous workflow execution |
| Campaigns | Audience selection, approval, scheduling, throttling and campaign reporting |
| Audit | Append-only record of security-sensitive and administrative actions |

Each module owns its models and business rules. Cross-module interactions should use documented service interfaces rather than importing internal implementation details.

## 3. Tenant isolation

Every organisation-owned record must be associated with an organisation. API querysets and service methods must derive the permitted organisation scope from the authenticated membership; clients must not be trusted to supply an arbitrary tenant identifier as proof of access.

Super Administrator access is a separately permissioned operational role. It must be explicit, auditable and protected with stronger authentication controls.

Database-level row security may be evaluated as defence in depth, but it does not replace application-level authorisation and tests.

## 4. Integration boundaries

### WhatsApp

Implement a provider interface around the Meta Cloud API. Keep Graph API version, phone-number identifier, WhatsApp Business Account identifier and access-token reference configurable per organisation. Do not build unofficial WhatsApp Web automation or browser-session scraping.

Webhook handling must:
- support Meta's verification handshake;
- validate request signatures using the configured app secret;
- reject invalid signatures;
- persist a minimal event envelope before asynchronous processing;
- deduplicate provider event identifiers;
- tolerate retries and out-of-order delivery updates.

### AI providers

Use a provider-neutral interface for text generation. Provider name, model, endpoint, parameters and secret reference are configuration, not hard-coded application constants. AI output must not bypass consent, messaging-window, template or organisation policy checks.

### Messaging policy

Outbound delivery must pass a central policy service. It should evaluate recipient consent and suppression, message category, approved-template requirements, applicable service-window rules, organisation limits and campaign throttles. Policy decisions should be explainable and auditable.

## 5. Data and background work

PostgreSQL is the source of truth. Redis is used for Celery broker/cache functions and must not be treated as durable message storage. Celery tasks must be idempotent, bounded, retry-aware and observable.

Persist provider message IDs and delivery statuses. Use transactional outbox-style dispatch or an equivalent reliable pattern so database commits and asynchronous sends cannot silently diverge.

## 6. Security baseline

- HTTPS in deployed environments.
- Secure, HttpOnly and appropriate SameSite cookie settings where cookie authentication is used.
- CSRF protection for session-authenticated browser requests.
- Short-lived access tokens and refresh-token rotation if token authentication is selected.
- MFA for privileged accounts.
- Least-privilege role permissions.
- Encryption at rest for provider credentials, with keys managed outside the database.
- Redaction of secrets and personal data from logs.
- Rate limits on authentication, webhook and message-send endpoints.
- File upload validation, size limits and safe media handling.
- Audit logging for credential changes, role changes, exports and campaign approvals.
- Dependency scanning, automated tests and backup/restore verification.

## 7. Delivery milestones

1. Runnable project skeleton and local development environment.
2. Authentication, organisations, memberships and RBAC.
3. Encrypted integration settings and audit trail.
4. Meta webhook verification and inbound event ingestion.
5. WhatsApp outbound adapter and delivery-status processing.
6. Contacts, consent and central messaging-policy enforcement.
7. Conversation operator interface.
8. AI provider adapters and controlled AI assistance.
9. Campaigns, automation, scheduling and reporting.
10. Hardening, observability, deployment and recovery testing.

A milestone is complete only when code, migrations, tests and operator documentation are present.
