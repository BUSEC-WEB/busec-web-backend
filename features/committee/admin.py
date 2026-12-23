from django.contrib import admin
from django.forms import BaseForm
from django.http import HttpRequest

from .models import Member
from .services import prepare_photo


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("name", "position", "tenure_year", "display_order", "created_at")
    list_filter = ("tenure_year",)
    search_fields = ("name", "position")
    ordering = ("-tenure_year", "display_order", "name")

    def save_model(
        self, request: HttpRequest, obj: Member, form: BaseForm, change: bool
    ) -> None:
        if "photo" in form.changed_data and obj.photo:
            obj.photo = prepare_photo(obj.photo)
        super().save_model(request, obj, form, change)
