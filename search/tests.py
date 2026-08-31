from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from documents.services import ingest_file
from matters.models import Matter, MatterMembership
from .query import parse_params, search_documents


class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("u", password="pw", role=Role.REVIEWER)
        cls.matter = Matter.objects.create(number="S-1", name="M", client_name="C")
        MatterMembership.objects.create(
            matter=cls.matter, user=cls.user, access_level=MatterMembership.AccessLevel.REVIEWER
        )
        cls.d1 = ingest_file(
            matter=cls.matter,
            uploaded_file=SimpleUploadedFile("wire.txt", b"approve the wire transfer to Cayman Holdings"),
            uploaded_by=cls.user,
        )
        cls.d2 = ingest_file(
            matter=cls.matter,
            uploaded_file=SimpleUploadedFile("lunch.txt", b"team lunch menu and catering options"),
            uploaded_by=cls.user,
        )

    def test_fulltext_match(self):
        params = parse_params({"q": "wire transfer"})
        results = list(search_documents(self.matter, params))
        self.assertIn(self.d1, results)
        self.assertNotIn(self.d2, results)

    def test_filter_by_custodian_and_ext(self):
        params = parse_params({"file_ext": "txt"})
        self.assertEqual(search_documents(self.matter, params).count(), 2)
        params = parse_params({"file_ext": "pdf"})
        self.assertEqual(search_documents(self.matter, params).count(), 0)

    def test_search_page_renders_and_saves(self):
        self.client.force_login(self.user)
        url = reverse("search:matter_search", args=[self.matter.pk])
        resp = self.client.get(url, {"q": "cayman"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.d1.control_number)

        save_url = reverse("search:save", args=[self.matter.pk])
        self.client.post(save_url + "?q=cayman", {"name": "Cayman docs", "shared": "on"})
        self.assertTrue(self.matter.saved_searches.filter(name="Cayman docs").exists())
