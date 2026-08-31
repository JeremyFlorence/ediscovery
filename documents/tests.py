from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.models import Role, User
from matters.models import Matter
from review.models import DocumentReview
from .models import Document
from .services import DuplicateDocument, ingest_batch, ingest_file


class IngestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("u", password="pw", role=Role.REVIEWER)
        cls.matter = Matter.objects.create(number="2026-1", name="M", client_name="C")

    def test_ingest_assigns_control_number_and_extracts_text(self):
        f = SimpleUploadedFile("note.txt", b"the quick brown fox jumped over the lazy dog")
        doc = ingest_file(matter=self.matter, uploaded_file=f, uploaded_by=self.user)
        self.assertEqual(doc.control_number, "2026-1-0000001")
        self.assertIn("quick brown fox", doc.extracted_text)
        self.assertEqual(doc.extraction_status, "done")
        self.assertTrue(DocumentReview.objects.filter(document=doc).exists())
        self.assertEqual(len(doc.sha256), 64)

    def test_sequential_control_numbers(self):
        for i in range(3):
            ingest_file(
                matter=self.matter,
                uploaded_file=SimpleUploadedFile(f"f{i}.txt", f"content {i}".encode()),
                uploaded_by=self.user,
            )
        nums = list(Document.objects.filter(matter=self.matter).values_list("control_number", flat=True))
        self.assertEqual(nums, ["2026-1-0000001", "2026-1-0000002", "2026-1-0000003"])

    def test_duplicate_detection_within_matter(self):
        ingest_file(
            matter=self.matter,
            uploaded_file=SimpleUploadedFile("a.txt", b"same bytes"),
            uploaded_by=self.user,
        )
        with self.assertRaises(DuplicateDocument):
            ingest_file(
                matter=self.matter,
                uploaded_file=SimpleUploadedFile("b.txt", b"same bytes"),
                uploaded_by=self.user,
            )

    def test_same_bytes_allowed_in_different_matter(self):
        other = Matter.objects.create(number="2026-2", name="M2", client_name="C")
        ingest_file(matter=self.matter, uploaded_file=SimpleUploadedFile("a.txt", b"x"), uploaded_by=self.user)
        doc = ingest_file(matter=other, uploaded_file=SimpleUploadedFile("a.txt", b"x"), uploaded_by=self.user)
        self.assertEqual(doc.matter, other)

    def test_batch_reports_counts(self):
        files = [
            SimpleUploadedFile("1.txt", b"one"),
            SimpleUploadedFile("2.txt", b"two"),
            SimpleUploadedFile("3.txt", b"two"),  # dup of #2
        ]
        upload = ingest_batch(matter=self.matter, files=files, uploaded_by=self.user)
        self.assertEqual(upload.received_count, 3)
        self.assertEqual(upload.ingested_count, 2)
        self.assertEqual(upload.duplicate_count, 1)

    def test_email_metadata_extraction(self):
        raw = (
            b"From: a@x.com\r\nTo: b@x.com\r\nSubject: Hello world\r\n"
            b"Date: Mon, 14 Apr 2025 09:12:00 -0400\r\n\r\nBody text here.\r\n"
        )
        doc = ingest_file(
            matter=self.matter, uploaded_file=SimpleUploadedFile("m.eml", raw), uploaded_by=self.user
        )
        self.assertEqual(doc.title, "Hello world")
        self.assertEqual(doc.author, "a@x.com")
        self.assertEqual(doc.doc_date.isoformat(), "2025-04-14")
