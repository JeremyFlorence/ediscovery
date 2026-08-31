from django.conf import settings
from django.db import models
from django.urls import reverse


class MatterQuerySet(models.QuerySet):
    def accessible_to(self, user):
        if not user.is_authenticated:
            return self.none()
        if user.is_firm_admin:
            return self
        return self.filter(memberships__user=user).distinct()


class Matter(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On hold"
        CLOSED = "closed", "Closed"
        ARCHIVED = "archived", "Archived"

    number = models.CharField(max_length=50, unique=True, help_text="Firm matter number, e.g. 2026-0142")
    name = models.CharField(max_length=255)
    client_name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    lead = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="led_matters"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_matters"
    )
    date_opened = models.DateField(null=True, blank=True)
    date_closed = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = MatterQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.number} — {self.name}"

    def get_absolute_url(self) -> str:
        return reverse("matters:detail", args=[self.pk])

    def user_can_access(self, user) -> bool:
        if user.is_firm_admin:
            return True
        return self.memberships.filter(user=user).exists()

    def access_level_for(self, user) -> str | None:
        if user.is_firm_admin:
            return MatterMembership.AccessLevel.LEAD
        m = self.memberships.filter(user=user).first()
        return m.access_level if m else None

    def user_can_manage(self, user) -> bool:
        return self.access_level_for(user) in {
            MatterMembership.AccessLevel.LEAD,
            MatterMembership.AccessLevel.ATTORNEY,
        }

    def user_can_review(self, user) -> bool:
        return self.access_level_for(user) in {
            MatterMembership.AccessLevel.LEAD,
            MatterMembership.AccessLevel.ATTORNEY,
            MatterMembership.AccessLevel.REVIEWER,
        }


class MatterMembership(models.Model):
    class AccessLevel(models.TextChoices):
        LEAD = "lead", "Matter lead"
        ATTORNEY = "attorney", "Attorney"
        REVIEWER = "reviewer", "Reviewer"
        OBSERVER = "observer", "Observer (read only)"

    matter = models.ForeignKey(Matter, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matter_memberships")
    access_level = models.CharField(max_length=20, choices=AccessLevel.choices, default=AccessLevel.REVIEWER)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("matter", "user")]
        ordering = ["matter", "user"]

    def __str__(self) -> str:
        return f"{self.user} on {self.matter.number} ({self.get_access_level_display()})"


class Custodian(models.Model):
    class EmploymentStatus(models.TextChoices):
        CURRENT = "current", "Current employee"
        FORMER = "former", "Former employee"
        THIRD_PARTY = "third_party", "Third party"

    matter = models.ForeignKey(Matter, on_delete=models.CASCADE, related_name="custodians")
    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    title = models.CharField(max_length=150, blank=True)
    department = models.CharField(max_length=150, blank=True)
    employment_status = models.CharField(
        max_length=20, choices=EmploymentStatus.choices, default=EmploymentStatus.CURRENT
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("matter", "name")]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("matters:custodian_detail", args=[self.matter_id, self.pk])

    @property
    def document_count(self) -> int:
        return self.documents.count()
