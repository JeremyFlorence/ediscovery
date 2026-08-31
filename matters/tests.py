from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from .models import Custodian, Matter, MatterMembership


class AccessControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("admin", password="pw", role=Role.ADMIN)
        cls.attorney = User.objects.create_user("att", password="pw", role=Role.ATTORNEY)
        cls.outsider = User.objects.create_user("out", password="pw", role=Role.REVIEWER)
        cls.reviewer = User.objects.create_user("rev", password="pw", role=Role.REVIEWER)
        cls.matter = Matter.objects.create(number="M-1", name="Case", client_name="Client")
        MatterMembership.objects.create(
            matter=cls.matter, user=cls.reviewer, access_level=MatterMembership.AccessLevel.REVIEWER
        )

    def test_admin_sees_all_matters(self):
        self.assertIn(self.matter, Matter.objects.accessible_to(self.admin))

    def test_outsider_cannot_access_matter(self):
        self.assertNotIn(self.matter, Matter.objects.accessible_to(self.outsider))
        self.client.force_login(self.outsider)
        resp = self.client.get(reverse("matters:detail", args=[self.matter.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_member_can_view_but_not_manage(self):
        self.client.force_login(self.reviewer)
        self.assertEqual(
            self.client.get(reverse("matters:detail", args=[self.matter.pk])).status_code, 200
        )
        resp = self.client.get(reverse("matters:custodian_create", args=[self.matter.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_reviewer_role_cannot_create_matter(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse("matters:create")).status_code, 403)

    def test_attorney_creates_matter_and_becomes_lead(self):
        self.client.force_login(self.attorney)
        resp = self.client.post(
            reverse("matters:create"),
            {"number": "M-2", "name": "New", "client_name": "C", "status": "active"},
        )
        self.assertEqual(resp.status_code, 302)
        m = Matter.objects.get(number="M-2")
        self.assertTrue(m.user_can_manage(self.attorney))
