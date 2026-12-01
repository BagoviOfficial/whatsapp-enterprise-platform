from rest_framework import serializers

from .models import Integration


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
        return value


class IntegrationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Integration
        fields = ("display_name", "description", "status", "config")

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Integration configuration must be a JSON object.")
        return value


class CredentialWriteSerializer(serializers.Serializer):
    credentials = serializers.JSONField()

    def validate_credentials(self, value):
        if not isinstance(value, dict) or not value:
            raise serializers.ValidationError("Credentials must be a non-empty JSON object.")
        if any(not isinstance(key, str) or not key.strip() for key in value):
            raise serializers.ValidationError("Credential field names must be non-empty strings.")
        return value
