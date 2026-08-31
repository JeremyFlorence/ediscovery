from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from matters.models import Custodian, Matter, MatterMembership
from .models import HoldNotice, LegalHold


class HoldTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.attorney = User.objects.create_user("att", password="pw", role=Role.ATTORNEY)
        cls.matter = Matter.objects.create(number="H-1", name="M", client_name="C")
        MatterMembership.objects.create(
            matter=cls.matter, user=cls.attorney, access_level=MatterMembership.AccessLevel.LEAD
        )
        cls.cust = Custodian.objects.create(matter=cls.matter, name="Jane Doe", email="jane@x.com")

    def test_activate_issues_notices(self):
        hold = LegalHold.objects.create(matter=self.matter, name="Hold", scope="everything")
        HoldNotice.objects.create(legal_hold=hold, custodian=self.cust)
        self.client.force_login(self.attorney)
        resp = self.client.post(reverse("holds:activate", args=[self.matter.pk, hold.pk]))
        self.assertEqual(resp.status_code, 302)
        hold.refresh_from_db()
        self.assertEqual(hold.status, LegalHold.Status.ACTIVE)
        self.assertIsNotNone(hold.notices.first().sent_at)

    def test_public_acknowledge_flow(self):
        hold = LegalHold.objects.create(matter=self.matter, name="Hold", scope="everything")
        notice = HoldNotice.objects.create(legal_hold=hold, custodian=self.cust)
        url = reverse("holds_public:acknowledge", args=[notice.token])
        self.assertEqual(self.client.get(url).status_code, 200)
        resp = self.client.post(url, {"full_name": "Jane Doe", "confirm": "on"})
        self.assertEqual(resp.status_code, 302)
        notice.refresh_from_db()
        self.assertEqual(notice.status, HoldNotice.Status.ACKNOWLEDGED)
        self.assertEqual(notice.acknowledgement_name, "Jane Doe")

    def test_acknowledgement_rate(self):
        hold = LegalHold.objects.create(matter=self.matter, name="H", scope="s")
        c2 = Custodian.objects.create(matter=self.matter, name="Bob")
        n1 = HoldNotice.objects.create(legal_hold=hold, custodian=self.cust)
        HoldNotice.objects.create(legal_hold=hold, custodian=c2)
        n1.acknowledge("Jane Doe")
        self.assertEqual(hold.acknowledgement_rate, 50)
