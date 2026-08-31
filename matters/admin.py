from django.contrib import admin

from .models import Custodian, Matter, MatterMembership


class MembershipInline(admin.TabularInline):
    model = MatterMembership
    extra = 0
    autocomplete_fields = ["user"]


class CustodianInline(admin.TabularInline):
    model = Custodian
    extra = 0


@admin.register(Matter)
class MatterAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "client_name", "status", "lead", "created_at")
    list_filter = ("status",)
    search_fields = ("number", "name", "client_name")
    inlines = [MembershipInline, CustodianInline]


@admin.register(Custodian)
class CustodianAdmin(admin.ModelAdmin):
    list_display = ("name", "matter", "email", "employment_status")
    list_filter = ("employment_status", "matter")
    search_fields = ("name", "email")


@admin.register(MatterMembership)
class MatterMembershipAdmin(admin.ModelAdmin):
    list_display = ("matter", "user", "access_level", "added_at")
    list_filter = ("access_level",)
