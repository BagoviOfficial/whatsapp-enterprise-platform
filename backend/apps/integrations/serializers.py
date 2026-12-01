from rest_framework import serializers

from .models import Integration


def _reject_secret_fields(value, path="config"):
    forbidden = {"access_token", "api_key", "client_secret", "app_secret", "password",
                 "token", "secret", "private_key", "webhook_verify_token"}
    if isinstance(value, dict):
        for key, child in value.items():
            normalised = str(key).strip().lower()
            if normalised in forbidden or normalised.endswith(("_secret", "_token", "_api_key", "_password")):
                raise serializers.ValidationError(
                    "Sensitive value at " + path + "." + str(key) + " must use the encrypted credentials endpoint."
                )
            _reject_secret_fields(child, path + "." + str(key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_secret_fields(child, path + "[" + str(index) + "]")

class IntegrationSerializer(serializers.ModelSerializer):
    credential_configured = serializers.SerializerMethodField()
    scope = serializers.CharField(read_only=True)

    class Meta:
        model = Integration
        fields = (
            "id", "organisation", "scope", "provider", "slug", "display_name",
            "description", "status", "config", "credential_configured",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "organisation", "scope", "provider", "slug",
            "credential_configured", "created_at", "updated_at",
        )

    def get_credential_configured(self, obj):
        return hasattr(obj, "credential")


class IntegrationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Integration
        fields = ("provider", "slug", "display_name", "description", "config")

    def validate_provider(self, value):
        value = value.strip().lower()
        if not value or len(value) > 50:
            raise serializers.ValidationError("Provide a valid provider identifier.")
        return value

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Integration configuration must be a JSON object.")
        _reject_secret_fields(value)
        return value


class IntegrationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Integration
        fields = ("display_name", "description", "status", "config")

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Integration configuration must be a JSON object.")
        _reject_secret_fields(value)
        return value

    def validate_status(self, value):
        if value == Integration.Status.ACTIVE and not hasattr(self.instance, "credential"):
            raise serializers.ValidationError("Store credentials before activating this integration.")
        return value


class CredentialWriteSerializer(serializers.Serializer):
    credentials = serializers.JSONField()

    def validate_credentials(self, value):
        if not isinstance(value, dict) or not value:
            raise serializers.ValidationError("Credentials must be a non-empty JSON object.")
        if any(not isinstance(key, str) or not key.strip() for key in value):
            raise serializers.ValidationError("Credential field names must be non-empty strings.")
        return value
