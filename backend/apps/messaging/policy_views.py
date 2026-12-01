from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.integrations.models import Integration
from apps.organisations.models import Organisation
from apps.organisations.rbac import has_org_capability
from .models import MessagingPolicy, WhatsAppConsent, WhatsAppContact, WhatsAppTemplate
from .serializers import ConsentGrantSerializer, MessagingPolicySerializer, TemplateRegisterSerializer


def _require_policy_permission(user, organisation_id):
    if not has_org_capability(user, organisation_id, "messaging.policy.manage"):
        raise PermissionDenied("Messaging policy management permission is required.")


class MessagingPolicyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        organisation_id = request.query_params.get("organisation_id")
        if not organisation_id:
            return Response({"organisation_id": "This parameter is required."}, status=400)
        organisation = get_object_or_404(Organisation, pk=organisation_id)
        _require_policy_permission(request.user, organisation.pk)
        policy, _ = MessagingPolicy.objects.get_or_create(organisation=organisation)
        return Response(MessagingPolicySerializer(policy).data)

    def patch(self, request):
        organisation_id = request.data.get("organisation_id")
        if not organisation_id:
            return Response({"organisation_id": "This field is required."}, status=400)
        organisation = get_object_or_404(Organisation, pk=organisation_id)
        _require_policy_permission(request.user, organisation.pk)
        policy, _ = MessagingPolicy.objects.get_or_create(organisation=organisation)
        serializer = MessagingPolicySerializer(policy, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        policy = serializer.save()
        record_event(actor=request.user, action="messaging.policy_updated", request=request, organisation_id=organisation.pk, target=policy, metadata={"enabled": policy.enabled, "allow_marketing": policy.allow_marketing})
        return Response(MessagingPolicySerializer(policy).data)


class ConsentGrantView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ConsentGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        organisation = get_object_or_404(Organisation, pk=data["organisation_id"])
        _require_policy_permission(request.user, organisation.pk)
        integration = get_object_or_404(Integration, pk=data["integration_id"], organisation=organisation, provider="meta_whatsapp", status=Integration.Status.ACTIVE)
        contact = get_object_or_404(WhatsAppContact, organisation=organisation, integration=integration, wa_id=data["wa_id"])
        consent, created = WhatsAppConsent.objects.update_or_create(contact=contact, purpose=data["purpose"], defaults={"status": WhatsAppConsent.Status.GRANTED, "source": data["source"], "evidence_reference": data["evidence_reference"], "granted_at": timezone.now(), "revoked_at": None})
        record_event(actor=request.user, action="messaging.consent_granted", request=request, organisation_id=organisation.pk, target=consent, metadata={"purpose": consent.purpose, "source": consent.source, "created": created})
        return Response({"status": consent.status, "purpose": consent.purpose, "contact_id": str(contact.pk)}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class ConsentRevokeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, consent_id):
        organisation_id = request.data.get("organisation_id")
        if not organisation_id:
            return Response({"organisation_id": "This field is required."}, status=400)
        organisation = get_object_or_404(Organisation, pk=organisation_id)
        _require_policy_permission(request.user, organisation.pk)
        consent = get_object_or_404(WhatsAppConsent, pk=consent_id, contact__organisation=organisation)
        consent.status = WhatsAppConsent.Status.REVOKED
        consent.revoked_at = timezone.now()
        consent.save(update_fields=["status", "revoked_at", "updated_at"])
        record_event(actor=request.user, action="messaging.consent_revoked", request=request, organisation_id=organisation.pk, target=consent, metadata={"purpose": consent.purpose, "source": "administrator"})
        return Response({"status": consent.status, "purpose": consent.purpose})


class TemplateRegisterView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = TemplateRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        organisation = get_object_or_404(Organisation, pk=data["organisation_id"])
        _require_policy_permission(request.user, organisation.pk)
        integration = get_object_or_404(Integration, pk=data["integration_id"], organisation=organisation, provider="meta_whatsapp", status=Integration.Status.ACTIVE)
        template, created = WhatsAppTemplate.objects.get_or_create(
            organisation=organisation, integration=integration,
            name=data["name"], language=data["language"],
            defaults={"category": data["category"], "status": WhatsAppTemplate.Status.PENDING},
        )
        if not created and template.category != data["category"]:
            return Response({"category": "A template with this name and language already exists with a different category."}, status=400)
        if created:
            record_event(actor=request.user, action="messaging.template_registered", request=request, organisation_id=organisation.pk, target=template, metadata={"name": template.name, "language": template.language, "category": template.category, "status": template.status})
        return Response({"id": template.pk, "name": template.name, "language": template.language, "category": template.category, "status": template.status}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
