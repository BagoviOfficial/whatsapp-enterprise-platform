from rest_framework.permissions import BasePermission
from .models import Membership

class IsOrganisationManager(BasePermission):
    message = "Organisation owner or administrator privileges are required."
    def has_permission(self, request, view):
        organisation_id = view.kwargs.get("organisation_id")
        if not organisation_id or not request.user.is_authenticated:
            return False
        return Membership.objects.filter(organisation_id=organisation_id, user=request.user, status=Membership.Status.ACTIVE, role__in=[Membership.Role.OWNER, Membership.Role.ADMIN]).exists()
