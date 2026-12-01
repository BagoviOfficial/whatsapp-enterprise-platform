"""Server-side integration execution boundary.

Only trusted backend code should call this module. Never serialise ExecutionContext,
credentials, provider request headers, or provider response bodies into task payloads,
logs, audit metadata, or API responses.
"""
from dataclasses import dataclass
from typing import Any

from .crypto import CredentialDecryptionError, CredentialEncryptionError, decrypt_credentials
from .models import Integration


class IntegrationExecutionError(Exception):
    """Safe, non-secret-bearing integration execution failure."""


@dataclass(frozen=True)
class ExecutionContext:
    integration_id: str
    organisation_id: str | None
    provider: str
    config: dict[str, Any]
    credentials: dict[str, Any]


def get_execution_context(*, integration_id, organisation_id=None, expected_provider=None):
    """Resolve an active integration and decrypt its credentials in process memory."""
    try:
        integration = Integration.objects.select_related("organisation").get(pk=integration_id)
    except (Integration.DoesNotExist, ValueError, TypeError) as exc:
        raise IntegrationExecutionError("Integration was not found.") from exc

    if integration.organisation_id is not None:
        if str(integration.organisation_id) != str(organisation_id):
            raise IntegrationExecutionError("Integration is outside the requested organisation scope.")
    elif organisation_id is not None:
        # Platform integrations may be used only through an explicit platform-level call.
        raise IntegrationExecutionError("Platform integration cannot be used in an organisation context.")

    if expected_provider and integration.provider != expected_provider:
        raise IntegrationExecutionError("Integration provider does not match the requested adapter.")
    if integration.status != Integration.Status.ACTIVE:
        raise IntegrationExecutionError("Integration is not active.")

    try:
        credentials = decrypt_credentials(integration)
    except (CredentialDecryptionError, CredentialEncryptionError) as exc:
        raise IntegrationExecutionError("Integration credentials are unavailable.") from exc

    return ExecutionContext(
        integration_id=str(integration.pk),
        organisation_id=str(integration.organisation_id) if integration.organisation_id else None,
        provider=integration.provider,
        config=dict(integration.config or {}),
        credentials=credentials,
    )



def prepare_provider_execution(*, integration_id, organisation_id=None, expected_provider=None):
    """Return a validated adapter/context pair for trusted application services."""
    from .providers.registry import get_adapter

    context = get_execution_context(
        integration_id=integration_id,
        organisation_id=organisation_id,
        expected_provider=expected_provider,
    )
    try:
        adapter = get_adapter(context.provider)
        adapter.validate(context)
    except ValueError as exc:
        raise IntegrationExecutionError("No compatible provider adapter is available.") from exc
    return adapter, context
