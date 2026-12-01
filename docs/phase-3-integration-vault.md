# Phase 3 — Integration registry and credential vault

## Scope

This stage establishes a shared integration foundation before provider-specific adapters are introduced.

- A registry stores provider identity, scope, non-secret configuration, lifecycle status and ownership metadata.
- Credentials are stored separately as authenticated ciphertext using AES-256-GCM.
- Encryption keys are supplied through deployment environment/secrets management, never through PostgreSQL or the application database.
- Ciphertext authentication is bound to the integration UUID, organisation scope and provider identifier (associated authenticated data).
- Credential APIs accept secrets for storage but never return plaintext or ciphertext.
- Credential updates, deletion and rotation create audit events.
- Registry configuration rejects common secret-bearing field names so API keys and tokens are not accidentally placed in plaintext JSON.
- Platform-scoped integrations are restricted to platform Super Administrators. Organisation-scoped integrations require the organisation `integrations.manage` capability.

## API

All endpoints require JWT authentication.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/integrations/?organisation_id=<uuid>` | List integrations for an organisation |
| POST | `/api/integrations/` | Create an organisation integration; include `scope: "organisation"` and `organisation_id` |
| GET | `/api/integrations/?scope=platform` | List platform integrations (Super Administrator only) |
| POST | `/api/integrations/` | Create a platform integration using `scope: "platform"` (Super Administrator only) |
| GET | `/api/integrations/<uuid>/` | Read registry metadata |
| PATCH | `/api/integrations/<uuid>/` | Update display metadata, status or non-secret configuration |
| PUT | `/api/integrations/<uuid>/credentials/` | Create or replace encrypted credentials |
| DELETE | `/api/integrations/<uuid>/credentials/` | Delete stored credentials |
| POST | `/api/integrations/<uuid>/credentials/rotate/` | Re-encrypt credentials with the active key |

Credential write example:

```json
{
  "credentials": {
    "access_token": "provided-at-runtime",
    "phone_number_id": "1234567890"
  }
}
```

The response contains only a storage status and key version. It does not echo submitted values.

## Key provisioning

Generate a 32-byte key in a secure environment:

```bash
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Store the result in a secrets manager or protected deployment environment. Do not commit it to Git, place it in a database, paste it into tickets, or expose it to the frontend.

Example environment configuration (replace placeholders with values supplied by the deployment secrets manager):

```bash
INTEGRATION_CREDENTIAL_ACTIVE_KEY=v1
INTEGRATION_CREDENTIAL_KEYS_JSON='{"v1":"<base64-encoded-32-byte-key>"}'
```

For key rotation, add a new key version while retaining the old version:

```bash
INTEGRATION_CREDENTIAL_ACTIVE_KEY=v2
INTEGRATION_CREDENTIAL_KEYS_JSON='{"v1":"<old-key>","v2":"<new-key>"}'
```

Then call the credential rotation endpoint for each integration. Keep the old key available until every credential encrypted with it has been re-encrypted and verified. Only then may the old key be retired. Maintain an encrypted, access-controlled backup of key material under the organisation's key-management policy.

## Security boundaries and operational notes

- AES-GCM provides confidentiality and integrity; the random 96-bit nonce is generated per encryption operation.
- The key version is stored beside the ciphertext so deployments can support controlled rotation.
- Associated data prevents ciphertext copied to a different integration, organisation or provider from decrypting successfully.
- Application logs, audit metadata and API responses must never include credential values.
- The admin interface deliberately omits encrypted payload fields.
- Do not store secrets in the registry `config` JSON. Secret-like keys are rejected by serializer validation, but this is a guardrail rather than a substitute for code review.
- Database administrators can still read ciphertext and can delete records. Protect database backups and restrict database access.
- Loss of all copies of a key version makes credentials encrypted with that version unrecoverable.
- Production deployments should use a dedicated KMS/HSM or managed secret service where available, and should add MFA for platform Super Administrators before production use.
- Provider adapters must retrieve credentials server-side through the vault service. They must not expose decrypted values to React, API serializers, task payloads, exception messages or logs.

## Verification

CI checks Django system configuration, migration consistency, PostgreSQL migration application, backend tests and the frontend build. Tests cover authenticated encryption/decryption, ciphertext binding, key rotation, cross-tenant access denial, secret-free API responses and rejection of secret-like plaintext configuration.

Provider-specific Meta WhatsApp and AI integrations are intentionally deferred to the next stage.
