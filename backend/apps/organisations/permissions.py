from rest_framework.permissions import BasePermission
from .models import Membership

class IsOrganisationManager(BasePermission):
    message = "Organisation owner or administrator privileges are required."
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.user.is_superuser and request.user.is_active:
            return True
        organisation_id = view.kwargs.get("organisation_id")
        if not organisation_id:
            return False
        return Membership.objects.filter(
            organisation_id=organisation_id,
            user=request.user,
            status=Membership.Status.ACTIVE,
            role__in=[Membership.Role.OWNER, Membership.Role.ADMIN],
        ).exists()
