from typing import Any

import nh3
from django.conf import settings
from django.db import models
from django.utils.text import slugify

from shared.models import SoftDeleteModel, TimeStampedModel
from shared.storage import StorageAlias

ALLOWED_HTML_TAGS: set[str] = {
    "a",
    "b",
    "blockquote",
    "br",
    "code",
    "div",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "s",
    "span",
    "strong",
    "u",
    "ul",
}

ALLOWED_HTML_ATTRIBUTES: dict[str, set[str]] = {
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height"},
}


class Category(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    class Meta(TimeStampedModel.Meta):
        verbose_name_plural = "categories"
        ordering = ("name",)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class Post(TimeStampedModel, SoftDeleteModel):
    class Type(models.TextChoices):
        ARTICLE = "article"
        POEM = "poem"
        LITERATURE = "literature"

    class Status(models.TextChoices):
        DRAFT = "draft"
        SUBMITTED = "submitted"
        PUBLISHED = "published"

    type = models.CharField(max_length=20, choices=Type.choices)
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    author_byline = models.CharField(max_length=255)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="posts",
    )
    cover_image = models.FileField(
        upload_to="posts/covers/", blank=True, storage=StorageAlias("cover_images")
    )
    cover_alt_text = models.CharField(max_length=255, blank=True)
    image_credit = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    publish_date = models.DateTimeField(null=True, blank=True)
    featured = models.BooleanField(default=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="posts"
    )

    class Meta(TimeStampedModel.Meta, SoftDeleteModel.Meta):
        ordering = ("-publish_date", "-created_at")

    def save(self, *args: Any, **kwargs: Any) -> None:
        update_fields = kwargs.get("update_fields")
        if update_fields is None or "body" in update_fields:
            self.body = nh3.clean(
                self.body,
                tags=ALLOWED_HTML_TAGS,
                attributes=ALLOWED_HTML_ATTRIBUTES,
            )

        if (
            update_fields is None or "title" in update_fields or "slug" in update_fields
        ) and (
            not self.slug
            or (self.status == Post.Status.DRAFT and self.publish_date is None)
        ):
            self.slug = self._build_unique_slug()

        super().save(*args, **kwargs)

    def _build_unique_slug(self) -> str:
        base = slugify(self.title)[:240] or "post"
        candidate = base
        counter = 2
        qs = Post.all_objects.exclude(pk=self.pk)
        while qs.filter(slug=candidate).exists():
            suffix = f"-{counter}"
            candidate = f"{base[: 255 - len(suffix)]}{suffix}"
            counter += 1
        return candidate

    def __str__(self) -> str:
        return self.title


class Media(TimeStampedModel):
    file = models.FileField(
        upload_to="posts/media/", storage=StorageAlias("public_media")
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_media",
    )
    alt_text = models.CharField(max_length=255)

    class Meta(TimeStampedModel.Meta):
        verbose_name_plural = "media"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return self.alt_text
