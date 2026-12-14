from django.test import TestCase

from management.auth import create_access_token
from management.models import User, UserRole
from organization.models import Organization

ORGANIZATION = {
    "name": "Everest Bank",
    "org_type": "BANK",
    "contact_email": "ops@everest.example",
}


class OrganizationAccessTests(TestCase):
    def auth_for(self, role):
        user = User.objects.create(wallet_address=f"0x{len(role):040x}", role=role)
        return {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(user)}"}

    def create(self, **headers):
        return self.client.post(
            "/api/organizations/",
            ORGANIZATION,
            content_type="application/json",
            **headers,
        )

    def test_anonymous_user_cannot_create_organization(self):
        response = self.create()

        self.assertEqual(response.status_code, 401)
        self.assertFalse(Organization.objects.exists())

    def test_anonymous_user_cannot_list_organizations(self):
        response = self.client.get("/api/organizations/")

        self.assertEqual(response.status_code, 401)

    def test_verifier_cannot_create_organization(self):
        response = self.create(**self.auth_for(UserRole.VERIFIER))

        self.assertEqual(response.status_code, 401)
        self.assertFalse(Organization.objects.exists())

    def test_admin_can_create_organization(self):
        response = self.create(**self.auth_for(UserRole.ADMIN))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["slug"], "everest-bank")
