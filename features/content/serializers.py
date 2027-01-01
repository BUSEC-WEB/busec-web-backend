from __future__ import annotations

from typing import Any

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from rest_framework.serializers import (
    CharField,
    ModelSerializer,
    SerializerMethodField,
    ValidationError,
)

from features.content.models import Category, Media, Post
from shared.image_resizer import resize_image


def _process_uploaded_image(value: UploadedFile) -> ContentFile[bytes]:
    try:
        resized_bytes = resize_image(value)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    return ContentFile(resized_bytes, name=value.name)


class CategorySerializer(ModelSerializer[Category]):
    class Meta:  # type: ignore
        model = Category  # pyright: ignore[reportAssignmentType]
        fields = ("id", "name", "slug")
        read_only_fields = ("id", "slug")


class PostSerializer(ModelSerializer[Post]):
    category_detail = CategorySerializer(source="category", read_only=True)
    author_username = CharField(source="author.username", read_only=True)
    cover_image_url = SerializerMethodField()

    class Meta:  # type: ignore
        model = Post  # pyright: ignore[reportAssignmentType]
        fields = (
            "id",
            "type",
            "title",
            "slug",
            "author_byline",
            "category",
            "category_detail",
            "cover_image",
            "cover_image_url",
            "cover_alt_text",
            "image_credit",
            "body",
            "status",
            "publish_date",
            "featured",
            "author",
            "author_username",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "slug",
            "status",
            "publish_date",
            "featured",
            "author",
            "created_at",
            "updated_at",
        )

    def get_cover_image_url(self, obj: Post) -> str | None:
        if not obj.cover_image:
            return None
        return obj.cover_image.url

    def validate_cover_image(
        self, value: UploadedFile | None
    ) -> ContentFile[bytes] | None:
        if value is None:
            return None
        return _process_uploaded_image(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        cover = attrs.get(
            "cover_image", self.instance.cover_image if self.instance else None
        )
        alt_text = attrs.get(
            "cover_alt_text", self.instance.cover_alt_text if self.instance else ""
        )
        if cover and not str(alt_text).strip():
            raise ValidationError(
                {"cover_alt_text": "Alt text is required when a cover image is set."}
            )
        return attrs


class MediaSerializer(ModelSerializer[Media]):
    url = SerializerMethodField()

    class Meta:  # type: ignore
        model = Media  # pyright: ignore[reportAssignmentType]
        fields = ("id", "file", "url", "alt_text", "uploaded_by", "created_at")
        read_only_fields = ("id", "url", "uploaded_by", "created_at")

    def get_url(self, obj: Media) -> str:
        return obj.file.url

    def validate_file(self, value: UploadedFile) -> ContentFile[bytes]:
        return _process_uploaded_image(value)

    def validate_alt_text(self, value: str) -> str:
        if not value.strip():
            raise ValidationError("Alt text is required.")
        return value
