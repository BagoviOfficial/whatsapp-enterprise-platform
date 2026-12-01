from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.organisations.rbac import has_org_capability
from apps.organisations.models import Organisation
from .crypto import (
    CredentialDecryptionError,
    CredentialEncryptionError,
    encrypt_credentials,
    rotate_credentials,
)
from .models import Integration, IntegrationCredential
from .serializers import (
    CredentialWriteSerializer,
    IntegrationCreateSerializer,
    IntegrationSerializer,
    IntegrationUpdateSerializer,
)


def _can_manage(user, integration):
    if user.is_superuser:
        return True
    return bool(
        integration.organisation_id
        and has_org_capability(
            user, integration.organisation_id, "integrations.manage"
        )
    )


class IntegrationCollectionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _scope_queryset(self, request):
        scope = request.query_params.get("scope", "organisation")
        if scope == "platform":
            if not request.user.is_superuser:
                raise PermissionDenied("Platform integrations are restricted to platform Super Administrators.")
            return Integration.objects.filter(organisation__isnull=True)
        if scope != "organisation":
            raise ValidationError({"scope": "Use 'organisation' or 'platform'."})
        organisation_id = request.query_params.get("organisation_id")
        if not organisation_id:
            raise ValidationError({"organisation_id": "This parameter is required for organisation integrations."})
        if not has_org_capability(request.user, organisation_id, "integrations.manage"):
            raise PermissionDenied("Organisation integration management permission is required.")
        return Integration.objects.filter(organisation_id=organisation_id)

    def get(self, request):
        queryset = self._scope_queryset(request).select_related("organisation").prefetch_related("credential")
        return Response(IntegrationSerializer(queryset, many=True).data)

    @transaction.atomic
    def post(self, request):
        scope = request.data.get("scope", "organisation")
        organisation = None
        if scope == "platform":
            if not request.user.is_superuser:
                raise PermissionDenied("Only platform Super Administrators can create platform integrations.")
        elif scope == "organisation":
            organisation_id = request.data.get("organisation_id")
            if not organisation_id or not has_org_capability(
                request.user, organisation_id, "integrations.manage"
            ):
                raise PermissionDenied("Organisation integration management permission is required.")
            organisation = get_object_or_404(Organisation, pk=organisation_id)
        else:
            raise ValidationError({"scope": "Use 'organisation' or 'platform'."})

        serializer = IntegrationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            integration = serializer.save(
                organisation=organisation,
                created_by=request.user,
                updated_by=request.user,
            )
        except IntegrityError:
            raise ValidationError({"slug": "An integration with this provider and slug already exists in this scope."})
        record_event(
            actor=request.user,
            action="integration.registry_created",
            request=request,
            organisation_id=integration.organisation_id,
            target=integration,
            metadata={"provider": integration.provider, "slug": integration.slug, "scope": integration.scope},
        )
        return Response(IntegrationSerializer(integration).data, status=status.HTTP_201_CREATED)


class IntegrationDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self, request, integration_id):
        integration = get_object_or_404(
            Integration.objects.select_related("organisation"), pk=integration_id
        )
        if not _can_manage(request.user, integration):
            raise PermissionDenied("You do not have permission to access this integration.")
        return integration

    def get(self, request, integration_id):
        integration = self.get_object(request, integration_id)
        return Response(IntegrationSerializer(integration).data)

    @transaction.atomic
    def patch(self, request, integration_id):
        integration = self.get_object(request, integration_id)
        serializer = IntegrationUpdateSerializer(integration, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        integration = serializer.save(updated_by=request.user)
        record_event(
            actor=request.user, action="integration.registry_updated", request=request,
            organisation_id=integration.organisation_id, target=integration,
            metadata={"provider": integration.provider, "slug": integration.slug},
        )
        return Response(IntegrationSerializer(integration).data)


class IntegrationCredentialView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self, request, integration_id):
        integration = get_object_or_404(Integration, pk=integration_id)
        if not _can_manage(request.user, integration):
            raise PermissionDenied("You do not have permission to manage this integration's credentials.")
        return integration

    @transaction.atomic
    def put(self, request, integration_id):
        integration = self.get_object(request, integration_id)
        serializer = CredentialWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            key_version, encrypted_payload = encrypt_credentials(
                integration, serializer.validated_data["credentials"]
            )
        except CredentialEncryptionError as exc:
            raise ValidationError({"credentials": str(exc)})
        IntegrationCredential.objects.update_or_create(
            integration=integration,
            defaults={"key_version": key_version, "encrypted_payload": encrypted_payload},
        )
        integration.updated_by = request.user
        integration.save(update_fields=["updated_by", "updated_at"])
        record_event(
            actor=request.user, action="integration.credentials_updated", request=request,
            organisation_id=integration.organisation_id, target=integration,
            metadata={"provider": integration.provider, "key_version": key_version},
        )
        return Response(
            {"status": "stored", "credential_configured": True, "key_version": key_version},
            status=status.HTTP_200_OK,
        )

    @transaction.atomic
    def delete(self, request, integration_id):
        integration = self.get_object(request, integration_id)
        deleted, _ = IntegrationCredential.objects.filter(integration=integration).delete()
        if deleted:
            record_event(
                actor=request.user, action="integration.credentials_deleted", request=request,
                organisation_id=integration.organisation_id, target=integration,
                metadata={"provider": integration.provider},
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class IntegrationCredentialRotateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, integration_id):
        integration = get_object_or_404(Integration.objects.select_for_update(), pk=integration_id)
        if not _can_manage(request.user, integration):
            raise PermissionDenied("You do not have permission to rotate this integration's credentials.")
        if not hasattr(integration, "credential"):
            raise ValidationError({"credentials": "No credentials are configured for this integration."})
        try:
            key_version = rotate_credentials(integration)
        except (CredentialEncryptionError, CredentialDecryptionError) as exc:
            raise ValidationError({"credentials": str(exc)})
        record_event(
            actor=request.user, action="integration.credentials_rotated", request=request,
            organisation_id=integration.organisation_id, target=integration,
            metadata={"provider": integration.provider, "key_version": key_version},
        )
        return Response({"status": "rotated", "key_version": key_version})
