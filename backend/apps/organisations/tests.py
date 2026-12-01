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
