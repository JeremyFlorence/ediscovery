from django.conf import settings
from django.db import models
from django.urls import reverse


class Responsiveness(models.TextChoices):
    UNREVIEWED = "unreviewed", "Unreviewed"
    RESPONSIVE = "responsive", "Responsive"
    NON_RESPONSIVE = "non_responsive", "Not responsive"
    FURTHER_REVIEW = "further_review", "Needs further review"


class Privilege(models.TextChoices):
    NOT_PRIVILEGED = "not_privileged", "Not privileged"
    PRIVILEGED = "privileged", "Privileged — withhold"
    PARTIAL = "partial", "Partially privileged — redact"


class Confidentiality(models.TextChoices):
    NONE = "none", "Not confidential"
    CONFIDENTIAL = "confidential", "Confidential"
    AEO = "aeo", "Highly confidential — attorneys' eyes only"


class DocumentReview(models.Model):
    document = models.OneToOneField(
        "documents.Document", on_delete=models.CASCADE, related_name="review", primary_key=True
    )
    responsiveness = models.CharField(
        max_length=20, choices=Responsiveness.choices, default=Responsiveness.UNREVIEWED, db_index=True
    )
    privilege = models.CharField(
        max_length=20, choices=Privilege.choices, default=Privilege.NOT_PRIVILEGED, db_index=True
    )
    privilege_basis = models.CharField(
        max_length=40, blank=True,
        help_text="e.g. Attorney-client, Work product",
    )
    confidentiality = models.CharField(
        max_length=20, choices=Confidentiality.choices, default=Confidentiality.NONE
    )
    key_document = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviews"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["document__control_number"]

    def __str__(self) -> str:
        return f"Review of {self.document.control_number}"

    @property
    def is_reviewed(self) -> bool:
        return self.responsiveness != Responsiveness.UNREVIEWED

    @property
    def produceable(self) -> bool:
        return (
            self.responsiveness == Responsiveness.RESPONSIVE
            and self.privilege != Privilege.PRIVILEGED
        )


class Tag(models.Model):
    class Kind(models.TextChoices):
        ISSUE = "issue", "Issue code"
        GENERAL = "general", "General"

    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="tags")
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.ISSUE)
    color = models.CharField(max_length=7, default="#64748b")
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("matter", "name")]
        ordering = ["kind", "name"]

    def __str__(self) -> str:
        return self.name


class DocumentTag(models.Model):
    document = models.ForeignKey("documents.Document", on_delete=models.CASCADE, related_name="tag_links")
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE, related_name="document_links")
    applied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("document", "tag")]

    def __str__(self) -> str:
        return f"{self.tag.name} → {self.document.control_number}"


class ReviewAssignment(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        COMPLETE = "complete", "Complete"

    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="assignments")
    name = models.CharField(max_length=150)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_assignments"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    documents = models.ManyToManyField("documents.Document", related_name="assignments", blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} → {self.assignee}"

    def get_absolute_url(self) -> str:
        return reverse("review:assignment_detail", args=[self.matter_id, self.pk])

    @property
    def progress(self) -> dict:
        docs = self.documents.all()
        total = docs.count()
        done = docs.filter(review__isnull=False).exclude(
            review__responsiveness=Responsiveness.UNREVIEWED
        ).count()
        return {"total": total, "done": done, "pct": round(done / total * 100) if total else 0}
