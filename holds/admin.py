from django.contrib import admin

from .models import HoldNotice, LegalHold


class HoldNoticeInline(admin.TabularInline):
    model = HoldNotice
    extra = 0
    readonly_fields = ("token", "sent_at", "acknowledged_at")


@admin.register(LegalHold)
class LegalHoldAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "status", "issued_at", "acknowledgement_rate")
    list_filter = ("status", "matter")
    inlines = [HoldNoticeInline]


@admin.register(HoldNotice)
class HoldNoticeAdmin(admin.ModelAdmin):
    list_display = ("custodian", "legal_hold", "status", "sent_at", "acknowledged_at", "reminder_count")
    list_filter = ("status",)
