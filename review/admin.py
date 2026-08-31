from django.contrib import admin

from .models import DocumentReview, DocumentTag, ReviewAssignment, Tag


@admin.register(DocumentReview)
class DocumentReviewAdmin(admin.ModelAdmin):
    list_display = ("document", "responsiveness", "privilege", "confidentiality", "key_document", "reviewed_by")
    list_filter = ("responsiveness", "privilege", "confidentiality", "key_document")
    raw_id_fields = ("document", "reviewed_by")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "kind", "color")
    list_filter = ("kind", "matter")


@admin.register(DocumentTag)
class DocumentTagAdmin(admin.ModelAdmin):
    list_display = ("tag", "document", "applied_by", "applied_at")
    raw_id_fields = ("document",)


@admin.register(ReviewAssignment)
class ReviewAssignmentAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "assignee", "status", "created_at")
    list_filter = ("status", "matter")
    filter_horizontal = ("documents",)
