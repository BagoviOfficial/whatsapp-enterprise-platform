import base64
import os

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.organisations.models import Membership, Organisation
from .crypto import CredentialDecryptionError, decrypt_credentials, encrypt_credentials, rotate_credentials
from .models import Integration, IntegrationCredential

User = get_user_model()


def test_key():
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


class IntegrationVaultTests(TestCase):
    def setUp(self):
        self.key = test_key()
        self.key_settings = {
            "INTEGRATION_CREDENTIAL_KEYS": {"test-v1": self.key},
            "INTEGRATION_CREDENTIAL_ACTIVE_KEY": "test-v1",
        }
        self.user = User.objects.create_user(
            email="owner@example.com", password="A-strong-test-password-123", is_active=True
        )
        self.organisation = Organisation.objects.create(
            name="Vault Test Org", slug="vault-test-org"
        )
        Membership.objects.create(
            organisation=self.organisation, user=self.user, role=Membership.Role.OWNER
        )
        self.integration = Integration.objects.create(
            organisation=self.organisation,
            provider="meta_whatsapp",
            slug="primary",
            display_name="Primary WhatsApp",
            created_by=self.user,
        )

    @override_settings()
    def test_credentials_are_encrypted_and_round_trip(self):
        from django.test import override_settings as apply_settings
        with apply_settings(**self.key_settings):
            version, envelope = encrypt_credentials(
                self.integration, {"access_token": "secret-value", "phone_number_id": "123"}
            )
            self.assertEqual(version, "test-v1")
            self.assertNotIn("secret-value", envelope)
            IntegrationCredential.objects.create(
                integration=self.integration, key_version=version, encrypted_payload=envelope
            )
            self.assertEqual(
                decrypt_credentials(self.integration),
                {"access_token": "secret-value", "phone_number_id": "123"},
            )

    def test_ciphertext_cannot_be_moved_to_another_integration(self):
        from django.test import override_settings as apply_settings
        with apply_settings(**self.key_settings):
            version, envelope = encrypt_credentials(self.integration, {"api_key": "secret"})
            other = Integration.objects.create(
                organisation=self.organisation,
                provider="openai",
                slug="secondary",
                display_name="Secondary AI",
            )
            IntegrationCredential.objects.create(
                integration=other, key_version=version, encrypted_payload=envelope
            )
            with self.assertRaises(CredentialDecryptionError):
                decrypt_credentials(other)

    def test_tenant_cannot_read_or_modify_another_tenants_integration(self):
        other_user = User.objects.create_user(
            email="other@example.com", password="A-strong-test-password-123"
        )
        other_org = Organisation.objects.create(name="Other Org", slug="other-org")
        Membership.objects.create(
            organisation=other_org, user=other_user, role=Membership.Role.OWNER
        )
        client = APIClient()
        client.force_authenticate(other_user)
        response = client.get(f"/api/integrations/{self.integration.id}/")
        self.assertEqual(response.status_code, 403)

    def test_credential_api_never_returns_plaintext_or_ciphertext(self):
        from django.test import override_settings as apply_settings
        with apply_settings(**self.key_settings):
            client = APIClient()
            client.force_authenticate(self.user)
            response = client.put(
                f"/api/integrations/{self.integration.id}/credentials/",
                {"credentials": {"access_token": "secret-value"}},
                format="json",
            )
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("secret-value", str(response.data))
            self.assertNotIn("encrypted_payload", response.data)
            stored = IntegrationCredential.objects.get(integration=self.integration)
            self.assertNotIn("secret-value", stored.encrypted_payload)

    def test_credentials_can_be_rotated_to_a_new_active_key(self):
        from django.test import override_settings as apply_settings
        second_key = test_key()
        with apply_settings(**self.key_settings):
            version, envelope = encrypt_credentials(self.integration, {"api_key": "rotation-secret"})
            IntegrationCredential.objects.create(
                integration=self.integration, key_version=version, encrypted_payload=envelope
            )
        rotated_settings = {
            "INTEGRATION_CREDENTIAL_KEYS": {"test-v1": self.key, "test-v2": second_key},
            "INTEGRATION_CREDENTIAL_ACTIVE_KEY": "test-v2",
        }
        with apply_settings(**rotated_settings):
            new_version = rotate_credentials(self.integration)
            self.assertEqual(new_version, "test-v2")
            self.assertEqual(decrypt_credentials(self.integration), {"api_key": "rotation-secret"})

    def test_plaintext_secret_fields_are_rejected_from_registry_config(self):
        from .serializers import IntegrationCreateSerializer
        serializer = IntegrationCreateSerializer(data={
            "provider": "openai", "slug": "unsafe", "display_name": "Unsafe config",
            "config": {"api_key": "must-not-be-plaintext"},
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("config", serializer.errors)