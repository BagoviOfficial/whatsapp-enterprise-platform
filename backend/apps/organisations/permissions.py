from rest_framework.permissions import BasePermission
from .rbac import has_org_capability

class HasOrganisationCapability(BasePermission):
    message = "Your organisation role does not grant this capability."
    def has_permission(self, request, view):
        capability = getattr(view, "required_capability", None)
        organisation_id = view.kwargs.get("organisation_id")
        return bool(capability and organisation_id and has_org_capability(request.user, organisation_id, capability))

class IsOrganisationManager(HasOrganisationCapability):
    message = "Organisation owner or administrator privileges are required."
    def has_permission(self, request, view):
        capability = getattr(view, "required_capability", "members.manage")
        organisation_id = view.kwargs.get("organisation_id")
        return bool(organisation_id and has_org_capability(request.user, organisation_id, capability))
