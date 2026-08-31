from django.conf import settings
from django.db import models


class SavedSearch(models.Model):
    matter = models.ForeignKey("matters.Matter", on_delete=models.CASCADE, related_name="saved_searches")
    name = models.CharField(max_length=150)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    query = models.CharField(max_length=500, blank=True)
    filters = models.JSONField(default=dict, blank=True)
    shared = models.BooleanField(default=True, help_text="Visible to everyone on the matter")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("matter", "owner", "name")]

    def __str__(self) -> str:
        return self.name

    @property
    def querystring(self) -> str:
        from urllib.parse import urlencode

        params = {}
        if self.query:
            params["q"] = self.query
        for key, value in (self.filters or {}).items():
            if value:
                params[key] = value
        return urlencode(params, doseq=True)
