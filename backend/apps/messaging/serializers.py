from rest_framework import serializers

from .models import MessagingPolicy, WhatsAppConsent


class MessagingPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = MessagingPolicy
        fields = (
            "enabled", "require_opt_in", "enforce_24_hour_window",
            "allow_freeform_inside_window", "require_approved_template_outside_window",
            "allow_marketing", "max_message_length", "updated_at",
        )
        read_only_fields = ("updated_at",)

    def validate_max_message_length(self, value):
        if value < 1 or value > 4096:
            raise serializers.ValidationError("Maximum message length must be between 1 and 4096.")
        return value


class ConsentGrantSerializer(serializers.Serializer):
    organisation_id = serializers.UUIDField()
    integration_id = serializers.UUIDField()
    wa_id = serializers.RegexField(r"^[1-9][0-9]{7,14}$")
    purpose = serializers.ChoiceField(choices=WhatsAppConsent.Purpose.choices)
    source = serializers.CharField(max_length=80)
    evidence_reference = serializers.CharField(max_length=180)

    def validate_source(self, value):
        if not value.strip():
            raise serializers.ValidationError("A consent source is required.")
        return value.strip()

    def validate_evidence_reference(self, value):
        if not value.strip():
            raise serializers.ValidationError("A consent evidence reference is required.")
        return value.strip()


class TemplateRegisterSerializer(serializers.Serializer):
    organisation_id = serializers.UUIDField()
    integration_id = serializers.UUIDField()
    name = serializers.RegexField(r"^[a-z0-9_]{1,512}$")
    language = serializers.RegexField(r"^[a-z]{2,3}(_[A-Z]{2})?$")
    category = serializers.ChoiceField(choices=[
        ("marketing", "Marketing"), ("utility", "Utility"), ("authentication", "Authentication")
    ])


class OutboundMessageCreateSerializer(serializers.Serializer):
    organisation_id = serializers.UUIDField()
    integration_id = serializers.UUIDField()
    recipient_wa_id = serializers.RegexField(r"^[1-9][0-9]{7,14}$")
    purpose = serializers.ChoiceField(choices=WhatsAppConsent.Purpose.choices)
    body = serializers.CharField(max_length=4096, trim_whitespace=False)
    idempotency_key = serializers.RegexField(r"^[A-Za-z0-9._:-]{8,128}$")

    def validate_body(self, value):
        if not value.strip():
            raise serializers.ValidationError("Message text must not be empty.")
        return value
