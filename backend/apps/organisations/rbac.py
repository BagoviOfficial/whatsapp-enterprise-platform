from .models import Membership

ROLE_CAPABILITIES = {
    Membership.Role.OWNER: frozenset({"organisation.manage", "members.manage", "integrations.manage", "messaging.policy.manage", "messaging.send", "messaging.view", "inbox.view", "inbox.reply", "inbox.assign", "contacts.view", "contacts.manage", "campaigns.manage", "reports.view", "audit.view"}),
    Membership.Role.ADMIN: frozenset({"organisation.manage", "members.manage", "integrations.manage", "messaging.policy.manage", "messaging.send", "messaging.view", "inbox.view", "inbox.reply", "inbox.assign", "contacts.view", "contacts.manage", "campaigns.manage", "reports.view", "audit.view"}),
    Membership.Role.SUPERVISOR: frozenset({"messaging.send", "messaging.view", "inbox.view", "inbox.reply", "inbox.assign", "contacts.view", "reports.view"}),
    Membership.Role.AGENT: frozenset({"messaging.send", "messaging.view", "inbox.view", "inbox.reply", "contacts.view"}),
    Membership.Role.ANALYST: frozenset({"messaging.view", "inbox.view", "contacts.view", "reports.view"}),
}


def has_org_capability(user, organisation_id, capability):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser:
        return True
    membership = Membership.objects.filter(
        user=user,
        organisation_id=organisation_id,
        status=Membership.Status.ACTIVE,
    ).only("role").first()
    return bool(membership and capability in ROLE_CAPABILITIES.get(membership.role, ()))
