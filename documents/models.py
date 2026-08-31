import hashlib
import os

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.urls import reverse


def document_upload_path(instance, filename):
    return f"matters/{instance.matter_id}/documents/{filename}"


class DocumentUpload(models.Model):
    """A batch load of one or more files into a matter."""

    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="uploads")
    custodian = models.ForeignKey(
        "matters.Custodian", null=True, blank=True, on_delete=models.SET_NULL, related_name="uploads"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="uploads"
    )
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    received_count = models.PositiveIntegerField(default=0)
    ingested_count = models.PositiveIntegerField(default=0)
    duplicate_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Upload #{self.pk} into {self.matter.number}"


class DocumentQuerySet(models.QuerySet):
    def accessible_to(self, user):
        from matters.models import Matter

        return self.filter(matter__in=Matter.objects.accessible_to(user))


class Document(models.Model):
    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="documents")
    custodian = models.ForeignKey(
        "matters.Custodian", null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    upload = models.ForeignKey(
        DocumentUpload, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="attachments"
    )

    control_number = models.CharField(max_length=40, editable=False, db_index=True)
    file = models.FileField(upload_to=document_upload_path)
    original_filename = models.CharField(max_length=512)
    file_ext = models.CharField(max_length=20, blank=True)
    media_type = models.CharField(max_length=120, blank=True)
    size_bytes = models.BigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, db_index=True)

    # Extracted / catalogued metadata
    title = models.CharField(max_length=512, blank=True)
    doc_date = models.DateField(null=True, blank=True)
    author = models.CharField(max_length=255, blank=True)
    source_path = models.CharField(max_length=1024, blank=True)
    page_count = models.PositiveIntegerField(null=True, blank=True)
    extracted_text = models.TextField(blank=True)
    extraction_status = models.CharField(
        max_length=20,
        default="pending",
        choices=[
            ("pending", "Pending"),
            ("done", "Extracted"),
            ("empty", "No text"),
            ("unsupported", "Unsupported type"),
            ("error", "Error"),
        ],
    )

    search_vector = SearchVectorField(null=True, editable=False)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="uploaded_documents"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    objects = DocumentQuerySet.as_manager()

    class Meta:
        ordering = ["control_number"]
        unique_together = [("matter", "sha256")]
        indexes = [
            GinIndex(fields=["search_vector"], name="document_search_gin"),
            models.Index(fields=["matter", "uploaded_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.control_number} {self.title or self.original_filename}"

    def get_absolute_url(self) -> str:
        return reverse("documents:detail", args=[self.pk])

    @property
    def is_attachment(self) -> bool:
        return self.parent_id is not None

    @property
    def size_display(self) -> str:
        size = float(self.size_bytes)
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"

    def assign_control_number(self):
        if self.control_number:
            return
        prefix = self.matter.number.replace(" ", "").upper()
        last = (
            Document.objects.filter(matter=self.matter)
            .exclude(pk=self.pk)
            .order_by("-control_number")
            .values_list("control_number", flat=True)
            .first()
        )
        seq = 1
        if last and "-" in last:
            try:
                seq = int(last.rsplit("-", 1)[1]) + 1
            except ValueError:
                seq = Document.objects.filter(matter=self.matter).count() + 1
        self.control_number = f"{prefix}-{seq:07d}"

    def save(self, *args, **kwargs):
        if not self.control_number and self.matter_id:
            self.assign_control_number()
        super().save(*args, **kwargs)


def compute_sha256(file_obj) -> str:
    digest = hashlib.sha256()
    for chunk in file_obj.chunks():
        digest.update(chunk)
    file_obj.seek(0)
    return digest.hexdigest()


def guess_ext(filename: str) -> str:
    return os.path.splitext(filename)[1].lower().lstrip(".")
