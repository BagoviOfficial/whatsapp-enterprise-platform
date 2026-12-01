# Phase 3B — Execution service and provider adapters

## Execution boundary

`apps.integrations.execution.get_execution_context()` is an internal backend API. It resolves an integration, enforces organisation/platform scope, checks active status and expected provider, then decrypts credentials in process memory. It never exposes a credential endpoint.

Do not serialise its returned context or credentials into Celery task arguments, logs, audit metadata, traces, analytics, API responses or frontend state. Background jobs should carry only integration and organisation UUIDs, then resolve credentials inside the worker immediately before use.

Organisation integrations require an exact organisation ID. Platform integrations are resolved only with an explicit platform-level call (`organisation_id=None`). Provider mismatch, inactive status, missing credentials and decryption failure fail closed.

## Provider adapters

- `meta_whatsapp`: official Meta WhatsApp Cloud API outbound text message operation.
- `openai_compatible`: HTTPS-only chat-completions adapter for OpenAI-compatible providers.

Both adapters accept an in-memory execution context and return a deliberately small success structure. Provider HTTP error bodies are discarded to prevent accidental secret disclosure. Neither adapter has a public API endpoint yet; application workflows must add consent, template, rate-limit, policy and audit enforcement before invoking outbound operations.

Meta credentials: `access_token`, `phone_number_id`. Non-secret config: optional `api_version` (defaults to `v26.0`).

AI credentials: `api_key`. Non-secret config: `base_url` (defaults to the OpenAI API base URL), and required `model`. Only HTTPS base URLs are accepted.

## Operational constraints

- Never put credentials in frontend requests other than the one-time encrypted vault write operation.
- Never log request headers, credential dictionaries, raw provider error bodies or full AI prompts by default.
- Configure outbound network egress, request timeouts and provider-specific quotas at deployment level.
- Add organisation-level consent, opt-out, template approval, throughput and spend controls before enabling production messaging.
- Configure webhook signature verification and idempotent event processing before receiving inbound Meta events.
- The adapters are backend foundations, not a production-ready messaging workflow.
