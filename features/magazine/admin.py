from django.contrib import admin

from .models import MagazineIssue


@admin.register(MagazineIssue)
class MagazineIssueAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title", "issue_date", "deleted_at")
    ordering = ("-issue_date",)

    def get_queryset(self, request):  # type: ignore[no-untyped-def]
        # Show soft-deleted issues too, so the site admin can fix or restore them.
        return MagazineIssue.all_objects.all()  # type: ignore[no-any-return, return-value]
