from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrator"
    ATTORNEY = "attorney", "Attorney"
    REVIEWER = "reviewer", "Reviewer"
    READONLY = "readonly", "Read only"


class User(AbstractUser):
    """Firm user. A single firm install; access to matters is granted per matter."""

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.REVIEWER)
    bar_number = models.CharField(max_length=50, blank=True)
    title = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["username"]

    @property
    def is_firm_admin(self) -> bool:
        return self.is_superuser or self.role == Role.ADMIN

    @property
    def can_manage_matters(self) -> bool:
        return self.is_firm_admin or self.role == Role.ATTORNEY

    @property
    def can_produce(self) -> bool:
        return self.is_firm_admin or self.role == Role.ATTORNEY

    def __str__(self) -> str:
        full = self.get_full_name()
        return f"{full} ({self.username})" if full else self.username
