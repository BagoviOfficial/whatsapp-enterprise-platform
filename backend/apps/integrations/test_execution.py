import base64
import os

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.organisations.models import Membership, Organisation
from .crypto import encrypt_credentials
from .execution import IntegrationExecutionError, get_execution_context, prepare_provider_execution
from .models import Integration, IntegrationCredential
from .providers.ai_openai_compatible import OpenAICompatibleAdapter
from .providers.base import ProviderError
from .providers.meta_whatsapp import MetaWhatsAppAdapter

User = get_user_model()


class IntegrationExecutionTests(TestCase):
    def setUp(self):
        self.key = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
        self.settings = {
            "INTEGRATION_CREDENTIAL_KEYS": {"test-v1": self.key},
            "INTEGRATION_CREDENTIAL_ACTIVE_KEY": "test-v1",
        }
        self.user = User.objects.create_user(email="exec@example.com", password="Strong-test-password-123")
        self.org = Organisation.objects.create(name="Execution Org", slug="execution-org")
        Membership.objects.create(organisation=self.org, user=self.user, role=Membership.Role.OWNER)
        self.integration = Integration.objects.create(
            organisation=self.org, provider="meta_whatsapp", slug="primary",
            display_name="Primary WhatsApp", status=Integration.Status.ACTIVE,
        )

    def add_credentials(self, values):
        version, payload = encrypt_credentials(self.integration, values)
        IntegrationCredential.objects.create(
            integration=self.integration, key_version=version, encrypted_payload=payload,
        )

    @override_settings()
    def test_active_integration_resolves_credentials_only_for_matching_tenant(self):
        with override_settings(**self.settings):
            self.add_credentials({"access_token": "test-token", "phone_number_id": "123456789"})
            context = get_execution_context(
                integration_id=self.integration.pk, organisation_id=self.org.pk,
                expected_provider="meta_whatsapp",
            )
            self.assertEqual(context.credentials["access_token"], "test-token")
            with self.assertRaises(IntegrationExecutionError):
                get_execution_context(integration_id=self.integration.pk, organisation_id="other-org")

    def test_missing_encryption_key_fails_closed(self):
        with override_settings(INTEGRATION_CREDENTIAL_KEYS={}, INTEGRATION_CREDENTIAL_ACTIVE_KEY=""):
            with self.assertRaises(IntegrationExecutionError):
                get_execution_context(integration_id=self.integration.pk, organisation_id=self.org.pk)

    def test_inactive_integration_is_rejected(self):
        with override_settings(**self.settings):
            self.add_credentials({"access_token": "test-token"})
            self.integration.status = Integration.Status.DISABLED
            self.integration.save(update_fields=["status"])
            with self.assertRaises(IntegrationExecutionError):
                get_execution_context(integration_id=self.integration.pk, organisation_id=self.org.pk)

    def test_missing_credentials_and_provider_mismatch_are_rejected(self):
        with override_settings(**self.settings):
            with self.assertRaises(IntegrationExecutionError):
                get_execution_context(integration_id=self.integration.pk, organisation_id=self.org.pk)
            self.add_credentials({"access_token": "test-token"})
            with self.assertRaises(IntegrationExecutionError):
                get_execution_context(
                    integration_id=self.integration.pk, organisation_id=self.org.pk,
                    expected_provider="openai_compatible",
                )

    def test_meta_adapter_validates_configuration_without_network_calls(self):
        with override_settings(**self.settings):
            self.add_credentials({"access_token": "test-token", "phone_number_id": "123456789"})
            context = get_execution_context(
                integration_id=self.integration.pk, organisation_id=self.org.pk,
                expected_provider="meta_whatsapp",
            )
            token, phone_id, version = MetaWhatsAppAdapter().validate(context)
            self.assertEqual((token, phone_id, version), ("test-token", "123456789", "v26.0"))

    def test_execution_service_returns_validated_provider_adapter(self):
        with override_settings(**self.settings):
            self.add_credentials({"access_token": "test-token", "phone_number_id": "123456789"})
            adapter, context = prepare_provider_execution(
                integration_id=self.integration.pk, organisation_id=self.org.pk,
                expected_provider="meta_whatsapp",
            )
            self.assertIsInstance(adapter, MetaWhatsAppAdapter)
            self.assertEqual(context.integration_id, str(self.integration.pk))

    def test_ai_adapter_requires_https_and_model(self):
        from .execution import ExecutionContext
        adapter = OpenAICompatibleAdapter()
        context = ExecutionContext("id", None, "openai_compatible", {"base_url": "http://unsafe.test", "model": "test"}, {"api_key": "key"})
        with self.assertRaises(ProviderError):
            adapter.validate(context)
