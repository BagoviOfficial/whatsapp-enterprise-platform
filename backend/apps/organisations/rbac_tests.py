from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Membership, Organisation
from .rbac import has_org_capability

User = get_user_model()

class OrganisationRoleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="agent@example.com", password="A-strong-test-password-123", is_active=True)
        self.organisation = Organisation.objects.create(name="Test Org", slug="test-org")
        Membership.objects.create(organisation=self.organisation, user=self.user, role=Membership.Role.AGENT)
    def test_agent_can_reply_but_cannot_manage_members(self):
        self.assertTrue(has_org_capability(self.user, self.organisation.id, "inbox.reply"))
        self.assertFalse(has_org_capability(self.user, self.organisation.id, "members.manage"))
    def test_suspended_membership_has_no_capabilities(self):
        Membership.objects.filter(user=self.user, organisation=self.organisation).update(status=Membership.Status.SUSPENDED)
        self.assertFalse(has_org_capability(self.user, self.organisation.id, "inbox.reply"))
