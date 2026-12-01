import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from .models import Invitation, Membership, Organisation
from .permissions import IsOrganisationManager
from .serializers import MembershipSerializer, OrganisationCreateSerializer, OrganisationSerializer

User = get_user_model()

class OrganisationListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        if self.request.user.is_superuser:
            return Organisation.objects.all()
        return Organisation.objects.filter(memberships__user=self.request.user, memberships__status=Membership.Status.ACTIVE).distinct()
    def get_serializer_class(self):
        return OrganisationCreateSerializer if self.request.method == "POST" else OrganisationSerializer
    def perform_create(self, serializer):
        org = serializer.save()
        record_event(actor=self.request.user, action="organisation.created", request=self.request, organisation_id=org.id, target=org)

class OrganisationDetailView(generics.RetrieveAPIView):
    serializer_class = OrganisationSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_url_kwarg = "organisation_id"
    def get_queryset(self):
        if self.request.user.is_superuser:
            return Organisation.objects.all()
        return Organisation.objects.filter(memberships__user=self.request.user, memberships__status=Membership.Status.ACTIVE).distinct()

class MembershipListView(generics.ListAPIView):
    serializer_class = MembershipSerializer
    permission_classes = [permissions.IsAuthenticated, IsOrganisationManager]
    required_capability = "members.manage"
    def get_queryset(self):
        return Membership.objects.filter(organisation_id=self.kwargs["organisation_id"], status=Membership.Status.ACTIVE).select_related("user", "organisation")

class InviteMemberView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsOrganisationManager]
    required_capability = "members.manage"
    def post(self, request, organisation_id):
        email = str(request.data.get("email", "")).strip().lower()
        role = request.data.get("role", Membership.Role.AGENT)
        allowed = {Membership.Role.ADMIN, Membership.Role.SUPERVISOR, Membership.Role.AGENT, Membership.Role.ANALYST}
        if not email or role not in allowed:
            return Response({"detail": "Provide a valid email and an assignable organisation role."}, status=400)
        organisation = Organisation.objects.get(pk=organisation_id)
        existing = User.objects.filter(email=email).first()
        if existing and Membership.objects.filter(organisation=organisation, user=existing).exists():
            return Response({"detail": "This user already has an organisation membership."}, status=409)
        raw_token = secrets.token_urlsafe(32)
        invitation = Invitation.objects.create(
            organisation=organisation, email=email, role=role,
            token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            invited_by=request.user, expires_at=timezone.now() + timedelta(hours=72),
        )
        record_event(actor=request.user, action="organisation.member_invited", request=request,
                     organisation_id=organisation.id, target=invitation,
                     metadata={"email": email, "role": role})
        # The token is returned once so a trusted mail-delivery service can send it.
        return Response({"invitation_id": invitation.id, "invitation_token": raw_token,
                         "expires_at": invitation.expires_at}, status=201)

class AcceptInvitationView(APIView):
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        token = str(request.data.get("token", ""))
        if not token:
            return Response({"detail": "Invitation token is required."}, status=400)
        digest = hashlib.sha256(token.encode()).hexdigest()
        invitation = Invitation.objects.select_for_update().filter(token_digest=digest).first()
        if not invitation or not invitation.is_usable:
            return Response({"detail": "Invitation is invalid, expired or already used."}, status=400)

        user = request.user if request.user.is_authenticated else None
        if user and user.email.lower() != invitation.email.lower():
            raise PermissionDenied("Sign in using the email address to which this invitation was sent.")
        if user is None:
            user = User.objects.filter(email=invitation.email).first()
            if user and user.is_active:
                raise PermissionDenied("Sign in to the invited account before accepting this invitation.")
            if user is None:
                password = request.data.get("password", "")
                try:
                    validate_password(password)
                except Exception as exc:
                    return Response({"password": list(getattr(exc, "messages", [str(exc)]))}, status=400)
                user = User.objects.create_user(
                    email=invitation.email,
                    password=password,
                    first_name=str(request.data.get("first_name", ""))[:150],
                    last_name=str(request.data.get("last_name", ""))[:150],
                    is_active=True,
                )
            else:
                password = request.data.get("password", "")
                try:
                    validate_password(password, user=user)
                except Exception as exc:
                    return Response({"password": list(getattr(exc, "messages", [str(exc)]))}, status=400)
                user.set_password(password)
                user.is_active = True
                user.save(update_fields=["password", "is_active"])

        membership, created = Membership.objects.get_or_create(
            organisation=invitation.organisation, user=user,
            defaults={"role": invitation.role, "status": Membership.Status.ACTIVE},
        )
        if not created:
            return Response({"detail": "An organisation membership already exists."}, status=409)
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["accepted_at"])
        record_event(actor=user, action="organisation.invitation_accepted", request=request,
                     organisation_id=invitation.organisation_id, target=membership)
        return Response(MembershipSerializer(membership).data, status=201)
