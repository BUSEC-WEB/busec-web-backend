from django.contrib import admin
from django.http import HttpRequest

from .models import MagazineIssue


@admin.register(MagazineIssue)
class MagazineIssueAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title", "issue_date", "deleted_at")
    ordering = ("-issue_date",)

    def get_queryset(self, request):  # type: ignore[no-untyped-def]
        # Show soft-deleted issues for inspection; executives restore them via the API.
        return MagazineIssue.all_objects.all()  # type: ignore[no-any-return, return-value]

    def has_delete_permission(self, request: HttpRequest, obj=None) -> bool:  # type: ignore
        return False
