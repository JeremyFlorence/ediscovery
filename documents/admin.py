from django.contrib import admin

from .models import Document, DocumentUpload


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "control_number", "title", "matter", "custodian", "file_ext", "extraction_status", "uploaded_at"
    )
    list_filter = ("extraction_status", "file_ext", "matter")
    search_fields = ("control_number", "title", "original_filename", "sha256")
    raw_id_fields = ("matter", "custodian", "parent", "upload", "uploaded_by")
    readonly_fields = ("sha256", "control_number", "search_vector", "size_bytes")


@admin.register(DocumentUpload)
class DocumentUploadAdmin(admin.ModelAdmin):
    list_display = ("id", "matter", "custodian", "uploaded_by", "received_count", "ingested_count", "duplicate_count", "created_at")
    list_filter = ("matter",)
