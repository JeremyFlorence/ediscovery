from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

admin.site.site_header = "eDiscovery Administration"
admin.site.site_title = "eDiscovery Admin"
admin.site.index_title = "Platform administration"


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("Firm profile", {"fields": ("role", "title", "bar_number")}),
    )
