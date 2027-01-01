from collections.abc import Sequence
from typing import ClassVar

from django.contrib import admin

from features.content.models import Category, Media, Post


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name", "slug", "created_at")
    search_fields = ("name", "slug")
    prepopulated_fields: ClassVar[dict[str, Sequence[str]]] = {"slug": ("name",)}


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "title",
        "type",
        "status",
        "category",
        "author",
        "featured",
        "publish_date",
        "deleted_at",
    )
    list_filter = ("type", "status", "featured", "category")
    search_fields = ("title", "slug", "author_byline")
    readonly_fields = ("created_at", "updated_at", "deleted_at")

    def get_queryset(self, request):  # type: ignore[no-untyped-def]
        return Post.all_objects.all()


@admin.register(Media)
class MediaAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("alt_text", "uploaded_by", "created_at")
    search_fields = ("alt_text", "uploaded_by__username")
    readonly_fields = ("created_at", "updated_at")
