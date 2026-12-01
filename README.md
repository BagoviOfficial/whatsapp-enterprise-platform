# BAGOVI Enterprise WhatsApp Platform

An extensible, multi-organisation communications and automation platform built by **BAGOVI TECHNOLOGIES**.

> **Status:** Initial architecture and repository foundation. Not yet production-ready.

## Product direction

The platform is designed around the official **Meta WhatsApp Cloud API**. It will provide a secure operator workspace for managing WhatsApp business accounts, contacts, conversations, approved message templates, consent, campaigns, automation and AI-assisted responses.

The system is not intended to be a single-purpose chatbot. Integrations and organisation-specific behaviour must remain configurable and replaceable.

## Planned technology

- **Backend:** Python, Django and Django REST Framework
- **Database:** PostgreSQL
- **Background processing and cache:** Celery and Redis
- **Frontend:** React with TypeScript
- **Messaging:** Meta WhatsApp Cloud API (official API only)
- **Deployment:** Docker Compose for development; production deployment documented separately

## Architectural principles

1. Modular Django apps with explicit domain boundaries.
2. Organisation-aware data access and tenant isolation.
3. Role-based access control and auditable administrative actions.
4. Secrets encrypted at rest and never returned in plaintext by configuration APIs.
5. Webhook signature verification, idempotent event handling and asynchronous processing.
6. Consent, opt-out and messaging-policy enforcement before outbound sends.
7. Provider adapters for AI services; no hard dependency on a single model vendor.
8. Automated tests, migrations and operational health checks before release.

## Repository map (planned)

```text
backend/
  config/                 Django project configuration
  apps/
    accounts/             Users, roles and authentication
    organisations/        Organisations and tenant membership
    integrations/         WhatsApp and AI provider configuration
    messaging/            Conversations, messages and delivery state
    contacts/             Contacts, consent and suppression
    webhooks/             Verified inbound Meta webhook events
    automation/           Rules, queues and workflows
    campaigns/            Campaign planning and execution
    audit/                Administrative and security audit trail
frontend/
  src/
    app/
    features/
    components/
docs/
  architecture.md
  security.md
  development.md
infra/
```

The actual structure will be introduced incrementally and kept aligned with implemented code.

## Getting started

The development environment and application bootstrap instructions will be added with the first runnable backend and frontend milestones. Do not deploy this initial repository foundation to production.

## Configuration

Runtime credentials belong in environment variables or the encrypted integration-settings service. Never commit real Meta access tokens, app secrets, webhook verification tokens, AI API keys, database passwords or production environment files.

## Security reporting

Do not publish exploitable details or credentials in public issues. Report suspected vulnerabilities privately to the repository maintainers.

---

**BAGOVI TECHNOLOGIES** | *Technically Speaking, Tactical Technology*
