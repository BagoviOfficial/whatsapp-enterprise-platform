from rest_framework.permissions import BasePermission

from apps.organisations.rbac import has_org_capability


class CanManageIntegration(BasePermission):
    message = "You do not have permission to manage this integration."

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        return bool(
            obj.organisation_id
            and has_org_capability(
                request.user, obj.organisation_id, "integrations.manage"
            )
        )
