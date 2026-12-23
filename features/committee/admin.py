from django.contrib import admin

from .models import Member


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("name", "position", "tenure_year", "display_order", "created_at")
    list_filter = ("tenure_year",)
    search_fields = ("name", "position")
    ordering = ("-tenure_year", "display_order", "name")
