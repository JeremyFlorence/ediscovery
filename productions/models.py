from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Production(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        LOCKED = "locked", "Locked"
        PRODUCED = "produced", "Produced"

    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="productions")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    bates_prefix = models.CharField(max_length=30, default="PROD")
    bates_padding = models.PositiveSmallIntegerField(default=7)
    bates_start = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    recipient = models.CharField(max_length=200, blank=True, help_text="Opposing party / requesting entity")
    confidentiality_note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="productions"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    produced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["matter", "bates_prefix"], name="unique_bates_prefix_per_matter")
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.bates_prefix})"

    def get_absolute_url(self) -> str:
        return reverse("productions:detail", args=[self.matter_id, self.pk])

    def format_bates(self, number: int) -> str:
        return f"{self.bates_prefix}{number:0{self.bates_padding}d}"

    @property
    def is_editable(self) -> bool:
        return self.status == self.Status.DRAFT

    @property
    def document_count(self) -> int:
        return self.items.count()

    @property
    def page_count(self) -> int:
        return sum(i.page_span for i in self.items.all())

    @property
    def bates_range(self) -> str:
        first = self.items.order_by("sequence").first()
        last = self.items.order_by("sequence").last()
        if not first:
            return "—"
        return f"{first.bates_begin} – {last.bates_end}"

    def lock(self):
        self.status = self.Status.LOCKED
        self.save(update_fields=["status"])

    def mark_produced(self):
        self.status = self.Status.PRODUCED
        self.produced_at = timezone.now()
        self.save(update_fields=["status", "produced_at"])


class ProductionDocument(models.Model):
    production = models.ForeignKey(Production, on_delete=models.CASCADE, related_name="items")
    document = models.ForeignKey("documents.Document", on_delete=models.CASCADE, related_name="production_items")
    sequence = models.PositiveIntegerField()
    bates_begin = models.CharField(max_length=50)
    bates_end = models.CharField(max_length=50)
    pages = models.PositiveIntegerField(default=1)
    redacted = models.BooleanField(default=False)

    class Meta:
        ordering = ["sequence"]
        unique_together = [("production", "document")]

    def __str__(self) -> str:
        return f"{self.bates_begin}"

    @property
    def page_span(self) -> int:
        return max(self.pages, 1)
