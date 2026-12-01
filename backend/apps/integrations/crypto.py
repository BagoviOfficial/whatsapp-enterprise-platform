import base64
import json
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings

from .models import IntegrationCredential


class CredentialEncryptionError(Exception):
    pass


class CredentialDecryptionError(Exception):
    pass


def _keyring():
    keys = getattr(settings, "INTEGRATION_CREDENTIAL_KEYS", {})
    if not isinstance(keys, dict) or not keys:
        raise CredentialEncryptionError(
            "Integration credential encryption keys are not configured."
        )
    decoded = {}
    for version, encoded in keys.items():
        try:
            if not isinstance(encoded, str):
                raise TypeError("Key must be a string.")
            key = base64.urlsafe_b64decode(encoded.encode("ascii"))
        except Exception as exc:
            raise CredentialEncryptionError(
                f"Integration credential key '{version}' is not valid URL-safe base64."
            ) from exc
        if len(key) != 32:
            raise CredentialEncryptionError(
                f"Integration credential key '{version}' must decode to exactly 32 bytes."
            )
        decoded[str(version)] = key
    return decoded


def _aad(integration):
    organisation_id = str(integration.organisation_id or "platform")
    return (
        f"bagovi-integration:v1:{integration.pk}:"
        f"{organisation_id}:{integration.provider}"
    ).encode("utf-8")


def encrypt_credentials(integration, credentials):
    if not integration.pk:
        raise CredentialEncryptionError("Save the integration before adding credentials.")
    if not isinstance(credentials, dict) or not credentials:
        raise CredentialEncryptionError("Credentials must be a non-empty JSON object.")

    active_version = getattr(settings, "INTEGRATION_CREDENTIAL_ACTIVE_KEY", "")
    key = _keyring().get(active_version)
    if key is None:
        raise CredentialEncryptionError(
            "The active integration credential encryption key is unavailable."
        )

    plaintext = json.dumps(
        credentials, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    if len(plaintext) > 65536:
        raise CredentialEncryptionError("Credential payload exceeds the 64 KB limit.")

    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _aad(integration))
    envelope = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
    return active_version, envelope


def decrypt_credentials(integration):
    try:
        credential = integration.credential
    except IntegrationCredential.DoesNotExist as exc:
        raise CredentialDecryptionError("No credentials are configured.") from exc

    key = _keyring().get(credential.key_version)
    if key is None:
        raise CredentialDecryptionError(
            f"Encryption key version '{credential.key_version}' is unavailable."
        )
    try:
        packed = base64.urlsafe_b64decode(credential.encrypted_payload.encode("ascii"))
        if len(packed) < 29:
            raise ValueError("Invalid encrypted envelope.")
        nonce, ciphertext = packed[:12], packed[12:]
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, _aad(integration))
        result = json.loads(plaintext.decode("utf-8"))
    except (InvalidTag, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CredentialDecryptionError(
            "Credential authentication or decryption failed."
        ) from exc
    if not isinstance(result, dict):
        raise CredentialDecryptionError("Decrypted credential payload is not an object.")
    return result


def rotate_credentials(integration, target_version=None):
    credentials = decrypt_credentials(integration)
    target_version = target_version or getattr(
        settings, "INTEGRATION_CREDENTIAL_ACTIVE_KEY", ""
    )
    if target_version != getattr(settings, "INTEGRATION_CREDENTIAL_ACTIVE_KEY", ""):
        raise CredentialEncryptionError("Rotation target must be the configured active key.")
    version, envelope = encrypt_credentials(integration, credentials)
    integration.credential.key_version = version
    integration.credential.encrypted_payload = envelope
    integration.credential.save(update_fields=["key_version", "encrypted_payload", "updated_at"])
    return version
