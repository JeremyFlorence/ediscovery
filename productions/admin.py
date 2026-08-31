from django.contrib import admin

from .models import Production, ProductionDocument


class ProductionDocumentInline(admin.TabularInline):
    model = ProductionDocument
    extra = 0
    readonly_fields = ("sequence", "bates_begin", "bates_end", "pages")
    raw_id_fields = ("document",)


@admin.register(Production)
class ProductionAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "bates_prefix", "status", "document_count", "produced_at")
    list_filter = ("status", "matter")
    inlines = [ProductionDocumentInline]


@admin.register(ProductionDocument)
class ProductionDocumentAdmin(admin.ModelAdmin):
    list_display = ("production", "sequence", "bates_begin", "bates_end", "pages", "redacted")
    raw_id_fields = ("document",)
