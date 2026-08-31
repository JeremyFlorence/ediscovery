import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class LegalHold(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        RELEASED = "released", "Released"

    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="legal_holds")
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    scope = models.TextField(help_text="What must be preserved (systems, date ranges, topics).")
    instructions = models.TextField(
        blank=True, help_text="Instructions sent to custodians in the hold notice."
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="issued_holds"
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("holds:detail", args=[self.matter_id, self.pk])

    def activate(self, user):
        self.status = self.Status.ACTIVE
        self.issued_by = user
        self.issued_at = timezone.now()
        self.save(update_fields=["status", "issued_by", "issued_at"])

    def release(self):
        self.status = self.Status.RELEASED
        self.released_at = timezone.now()
        self.save(update_fields=["status", "released_at"])

    @property
    def acknowledgement_rate(self) -> int:
        notices = self.notices.all()
        total = notices.count()
        if not total:
            return 0
        acked = notices.filter(status=HoldNotice.Status.ACKNOWLEDGED).count()
        return round(acked / total * 100)


class HoldNotice(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting acknowledgement"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RELEASED = "released", "Released"

    legal_hold = models.ForeignKey(LegalHold, on_delete=models.CASCADE, related_name="notices")
    custodian = models.ForeignKey(
        "matters.Custodian", on_delete=models.CASCADE, related_name="hold_notices"
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_reminder_at = models.DateTimeField(null=True, blank=True)
    reminder_count = models.PositiveIntegerField(default=0)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledgement_name = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = [("legal_hold", "custodian")]
        ordering = ["custodian__name"]

    def __str__(self) -> str:
        return f"{self.custodian.name} — {self.get_status_display()}"

    def acknowledge(self, name: str):
        self.status = self.Status.ACKNOWLEDGED
        self.acknowledged_at = timezone.now()
        self.acknowledgement_name = name[:200]
        self.save(update_fields=["status", "acknowledged_at", "acknowledgement_name"])

    def get_acknowledge_url(self) -> str:
        return reverse("holds_public:acknowledge", args=[self.token])
