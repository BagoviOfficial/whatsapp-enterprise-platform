from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Membership, Organisation
User = get_user_model()

class OrganisationAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="owner@example.com", password="A-strong-test-password-123", is_active=True)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
    def test_creator_becomes_active_owner(self):
        response = self.client.post("/api/organisations/", {"name": "Example Organisation", "email": "office@example.com"}, format="json")
        self.assertEqual(response.status_code, 201)
        org = Organisation.objects.get(pk=response.data["id"])
        membership = Membership.objects.get(organisation=org, user=self.user)
        self.assertEqual(membership.role, Membership.Role.OWNER)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)
    def test_user_cannot_list_another_tenants_members(self):
        other = User.objects.create_user(email="other@example.com", password="A-strong-test-password-123")
        org = Organisation.objects.create(name="Private Org", slug="private-org")
        Membership.objects.create(organisation=org, user=other, role=Membership.Role.OWNER)
        response = self.client.get(f"/api/organisations/{org.id}/members/")
        self.assertEqual(response.status_code, 403)


from .rbac import has_org_capability

class OrganisationCapabilityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="agent@example.com", password="A-strong-test-password-123", is_active=True)
        self.organisation = Organisation.objects.create(name="Capability Org", slug="capability-org")
        Membership.objects.create(organisation=self.organisation, user=self.user, role=Membership.Role.AGENT)
    def test_agent_can_reply_but_cannot_manage_members(self):
        self.assertTrue(has_org_capability(self.user, self.organisation.id, "inbox.reply"))
        self.assertFalse(has_org_capability(self.user, self.organisation.id, "members.manage"))
    def test_suspended_membership_has_no_capabilities(self):
        Membership.objects.filter(user=self.user, organisation=self.organisation).update(status=Membership.Status.SUSPENDED)
        self.assertFalse(has_org_capability(self.user, self.organisation.id, "inbox.reply"))
