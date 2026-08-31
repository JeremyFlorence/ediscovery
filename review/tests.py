from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from documents.services import ingest_file
from matters.models import Matter, MatterMembership
from .models import DocumentReview, DocumentTag, Responsiveness, Tag
from .services import apply_bulk_action


class ReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.reviewer = User.objects.create_user("rev", password="pw", role=Role.REVIEWER)
        cls.observer = User.objects.create_user("obs", password="pw", role=Role.READONLY)
        cls.matter = Matter.objects.create(number="R-1", name="M", client_name="C")
        MatterMembership.objects.create(
            matter=cls.matter, user=cls.reviewer, access_level=MatterMembership.AccessLevel.REVIEWER
        )
        MatterMembership.objects.create(
            matter=cls.matter, user=cls.observer, access_level=MatterMembership.AccessLevel.OBSERVER
        )
        cls.docs = [
            ingest_file(
                matter=cls.matter,
                uploaded_file=SimpleUploadedFile(f"d{i}.txt", f"body {i}".encode()),
                uploaded_by=cls.reviewer,
            )
            for i in range(3)
        ]
        cls.tag = Tag.objects.create(matter=cls.matter, name="Issue A")

    def test_code_document_via_view(self):
        self.client.force_login(self.reviewer)
        url = reverse("review:code_document", args=[self.matter.pk, self.docs[0].pk])
        resp = self.client.post(url, {
            "responsiveness": "responsive", "privilege": "not_privileged",
            "confidentiality": "none",
        })
        self.assertEqual(resp.status_code, 302)
        review = DocumentReview.objects.get(document=self.docs[0])
        self.assertEqual(review.responsiveness, "responsive")
        self.assertEqual(review.reviewed_by, self.reviewer)

    def test_observer_cannot_code(self):
        self.client.force_login(self.observer)
        url = reverse("review:code_document", args=[self.matter.pk, self.docs[0].pk])
        resp = self.client.post(url, {"responsiveness": "responsive"})
        self.assertEqual(resp.status_code, 403)

    def test_bulk_set_responsiveness(self):
        n = apply_bulk_action(
            self.matter, "responsiveness", "non_responsive",
            [d.pk for d in self.docs], self.reviewer,
        )
        self.assertEqual(n, 3)
        self.assertEqual(
            DocumentReview.objects.filter(responsiveness="non_responsive").count(), 3
        )

    def test_bulk_add_and_remove_tag(self):
        apply_bulk_action(self.matter, "add_tag", str(self.tag.pk), [self.docs[0].pk], self.reviewer)
        self.assertTrue(DocumentTag.objects.filter(document=self.docs[0], tag=self.tag).exists())
        apply_bulk_action(self.matter, "remove_tag", str(self.tag.pk), [self.docs[0].pk], self.reviewer)
        self.assertFalse(DocumentTag.objects.filter(document=self.docs[0], tag=self.tag).exists())

    def test_bulk_rejects_invalid_value(self):
        with self.assertRaises(ValueError):
            apply_bulk_action(self.matter, "responsiveness", "bogus", [self.docs[0].pk], self.reviewer)
