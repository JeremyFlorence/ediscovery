"""Document ingestion: hashing, dedup, text + metadata extraction, FTS indexing."""

from __future__ import annotations

import logging

from django.contrib.postgres.search import SearchVector
from django.db import connection, transaction

from review.models import DocumentReview
from .models import Document, DocumentUpload, compute_sha256, guess_ext
from .extract import extract

log = logging.getLogger(__name__)


class DuplicateDocument(Exception):
    def __init__(self, existing: Document):
        self.existing = existing
        super().__init__(f"Duplicate of {existing.control_number}")


def ingest_file(*, matter, uploaded_file, uploaded_by=None, custodian=None, upload=None, parent=None) -> Document:
    """Ingest a single uploaded file. Raises DuplicateDocument if the SHA-256
    already exists in the matter."""

    sha = compute_sha256(uploaded_file)
    existing = Document.objects.filter(matter=matter, sha256=sha).first()
    if existing:
        raise DuplicateDocument(existing)

    name = getattr(uploaded_file, "name", "upload.bin")
    doc = Document(
        matter=matter,
        custodian=custodian,
        upload=upload,
        parent=parent,
        original_filename=name[:512],
        file_ext=guess_ext(name),
        media_type=getattr(uploaded_file, "content_type", "") or "",
        size_bytes=getattr(uploaded_file, "size", 0) or 0,
        sha256=sha,
        uploaded_by=uploaded_by,
    )
    doc.file = uploaded_file
    with transaction.atomic():
        doc.save()
        _extract_into(doc)
        DocumentReview.objects.get_or_create(document=doc)
        reindex(doc)
    return doc


def _extract_into(doc: Document) -> None:
    try:
        doc.file.open("rb")
        result = extract(doc.file, doc.file_ext)
    except Exception:  # pragma: no cover - defensive
        log.exception("Extraction failed for document %s", doc.pk)
        doc.extraction_status = "error"
        doc.save(update_fields=["extraction_status"])
        return
    finally:
        try:
            doc.file.close()
        except Exception:
            pass

    doc.extracted_text = result.text or ""
    doc.page_count = result.page_count
    doc.title = (result.title or doc.original_filename)[:512]
    doc.author = (result.author or "")[:255]
    doc.doc_date = result.date
    doc.extraction_status = result.status
    doc.save(
        update_fields=[
            "extracted_text", "page_count", "title", "author", "doc_date", "extraction_status"
        ]
    )


def reindex(doc: Document) -> None:
    """Recompute the full-text search vector for one document (Postgres only)."""

    if connection.vendor != "postgresql":
        return
    Document.objects.filter(pk=doc.pk).update(
        search_vector=(
            SearchVector("title", weight="A")
            + SearchVector("original_filename", weight="B")
            + SearchVector("author", weight="B")
            + SearchVector("extracted_text", weight="C")
        )
    )


def reindex_matter(matter) -> int:
    count = 0
    for doc in Document.objects.filter(matter=matter):
        reindex(doc)
        count += 1
    return count


@transaction.atomic
def ingest_batch(*, matter, files, uploaded_by, custodian=None, note="") -> DocumentUpload:
    upload = DocumentUpload.objects.create(
        matter=matter, custodian=custodian, uploaded_by=uploaded_by, note=note, received_count=len(files)
    )
    ingested = duplicates = 0
    for f in files:
        try:
            ingest_file(
                matter=matter, uploaded_file=f, uploaded_by=uploaded_by, custodian=custodian, upload=upload
            )
            ingested += 1
        except DuplicateDocument:
            duplicates += 1
    upload.ingested_count = ingested
    upload.duplicate_count = duplicates
    upload.save(update_fields=["ingested_count", "duplicate_count"])
    return upload
