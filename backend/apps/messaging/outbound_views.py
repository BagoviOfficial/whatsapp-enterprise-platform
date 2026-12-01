from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.integrations.models import Integration
from apps.organisations.models import Organisation
from apps.organisations.rbac import has_org_capability
from .serializers import OutboundMessageCreateSerializer
from .services import OutboundEnqueueError, enqueue_text_message


class OutboundMessageCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = OutboundMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        organisation = get_object_or_404(Organisation, pk=data["organisation_id"])
        if not has_org_capability(request.user, organisation.pk, "messaging.send"):
            raise PermissionDenied("Messaging send permission is required.")
        get_object_or_404(
            Integration, pk=data["integration_id"], organisation=organisation,
            provider="meta_whatsapp", status=Integration.Status.ACTIVE,
        )
        try:
            message, created = enqueue_text_message(
                organisation_id=organisation.pk,
                integration_id=data["integration_id"],
                recipient_wa_id=data["recipient_wa_id"],
                purpose=data["purpose"], body=data["body"],
                idempotency_key=data["idempotency_key"], actor=request.user,
            )
        except OutboundEnqueueError as exc:
            error_status = status.HTTP_429_TOO_MANY_REQUESTS if exc.code in {
                "rate_limit_exceeded", "rate_limiter_unavailable"
            } else status.HTTP_400_BAD_REQUEST
            return Response({"code": exc.code, "detail": str(exc)}, status=error_status)
        return Response({
            "id": str(message.pk), "status": message.status,
            "created": created, "created_at": message.created_at,
        }, status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK)
