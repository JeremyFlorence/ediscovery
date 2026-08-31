from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from accounts.models import Role, User
from documents.services import ingest_file
from matters.models import Matter
from review.models import DocumentReview, Privilege, Responsiveness
from .models import Production
from .services import build_production, eligible_documents, production_load_file


class ProductionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("u", password="pw", role=Role.ATTORNEY)
        cls.matter = Matter.objects.create(number="P-1", name="M", client_name="C")
        cls.docs = []
        for i in range(4):
            d = ingest_file(
                matter=cls.matter,
                uploaded_file=SimpleUploadedFile(f"d{i}.txt", f"content number {i}".encode()),
                uploaded_by=cls.user,
            )
            d.page_count = 2
            d.save(update_fields=["page_count"])
            cls.docs.append(d)

        # doc0, doc1 responsive; doc2 privileged; doc3 non-responsive
        cls._code(cls.docs[0], Responsiveness.RESPONSIVE, Privilege.NOT_PRIVILEGED)
        cls._code(cls.docs[1], Responsiveness.RESPONSIVE, Privilege.PARTIAL)
        cls._code(cls.docs[2], Responsiveness.RESPONSIVE, Privilege.PRIVILEGED)
        cls._code(cls.docs[3], Responsiveness.NON_RESPONSIVE, Privilege.NOT_PRIVILEGED)

    @staticmethod
    def _code(doc, resp, priv):
        r, _ = DocumentReview.objects.get_or_create(document=doc)
        r.responsiveness, r.privilege = resp, priv
        r.save()

    def test_eligible_excludes_privileged_and_nonresponsive(self):
        eligible = list(eligible_documents(self.matter))
        self.assertEqual({d.pk for d in eligible}, {self.docs[0].pk, self.docs[1].pk})

    def test_build_assigns_sequential_bates_by_pages(self):
        prod = Production.objects.create(matter=self.matter, name="Vol 1", bates_prefix="ABC", bates_padding=6)
        count = build_production(prod, eligible_documents(self.matter))
        self.assertEqual(count, 2)
        items = list(prod.items.order_by("sequence"))
        self.assertEqual(items[0].bates_begin, "ABC000001")
        self.assertEqual(items[0].bates_end, "ABC000002")
        self.assertEqual(items[1].bates_begin, "ABC000003")
        self.assertEqual(items[1].bates_end, "ABC000004")
        self.assertTrue(items[1].redacted)  # partial privilege

    def test_locked_production_cannot_rebuild(self):
        prod = Production.objects.create(matter=self.matter, name="Vol 2", bates_prefix="XYZ")
        build_production(prod, eligible_documents(self.matter))
        prod.lock()
        with self.assertRaises(ValueError):
            build_production(prod, eligible_documents(self.matter))

    def test_load_file_has_row_per_document(self):
        prod = Production.objects.create(matter=self.matter, name="Vol 3", bates_prefix="LF")
        build_production(prod, eligible_documents(self.matter))
        content = production_load_file(prod)
        self.assertEqual(content.strip().count("\n"), 2)  # header + 2 rows -> 2 newlines
