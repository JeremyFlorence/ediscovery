from django.contrib import admin

from .models import SavedSearch


@admin.register(SavedSearch)
class SavedSearchAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "owner", "query", "shared", "created_at")
    list_filter = ("shared", "matter")
