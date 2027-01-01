import io
from collections.abc import Callable
from typing import Any

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from features.accounts.factories import JournalistFactory, SiteAdminFactory
from features.accounts.models import User
from features.content import services
from features.content.factories import CategoryFactory, PostFactory
from features.content.models import Media, Post
from shared.exceptions import InvalidTransition

pytestmark = pytest.mark.django_db

POSTS_URL = reverse("content:post-list")
MEDIA_URL = reverse("content:media-list")
PUBLIC_POSTS_URL = reverse("content:public-post-list")
CATEGORIES_URL = reverse("content:category-list")


def make_image_upload(
    name: str = "image.jpg", size: tuple[int, int] = (200, 100)
) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", size, color="blue").save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def post_detail_url(pk: int) -> str:
    return reverse("content:post-detail", kwargs={"pk": pk})


def post_action_url(pk: int, action: str) -> str:
    return reverse(f"content:post-{action}", kwargs={"pk": pk})


def public_post_detail_url(slug: str) -> str:
    return reverse("content:public-post-detail", kwargs={"slug": slug})


def test_post_body_is_sanitised_with_nh3_while_preserving_poem_spacing() -> None:
    poem = "First line,\n    indented second\n\nnew stanza"
    post = PostFactory.create(
        type=Post.Type.POEM,
        body=f'<p>{poem}</p><script>alert("xss")</script><b onclick="evil()">hi</b>',
    )
    post.refresh_from_db()
    assert "<script>" not in post.body
    assert "onclick" not in post.body
    assert poem in post.body
    assert "<b>hi</b>" in post.body


def test_slug_updates_on_draft_clashes_are_resolved_and_frozen_on_publish() -> None:
    first = PostFactory.create(title="Campus Voice")
    second = PostFactory.create(title="Campus Voice")
    assert first.slug == "campus-voice"
    assert second.slug == "campus-voice-2"

    first.title = "Updated Title"
    first.save()
    assert first.slug == "updated-title"

    services.submit(first)
    services.publish(first)
    first.title = "After Publish"
    first.save()
    assert first.slug == "updated-title"

    services.unpublish(first)
    first.title = "After Unpublish"
    first.save()
    assert first.slug == "updated-title"


def test_unpublish_service_rules() -> None:
    post = PostFactory.create(status=Post.Status.PUBLISHED, featured=True)
    original_slug = post.slug
    original_publish_date = post.publish_date

    services.unpublish(post)
    post.refresh_from_db()

    assert post.status == Post.Status.SUBMITTED
    assert post.featured is False
    assert post.slug == original_slug
    assert post.publish_date == original_publish_date


@pytest.mark.parametrize("start", [Post.Status.DRAFT, Post.Status.SUBMITTED])
def test_unpublish_disallowed_for_non_published_posts(start: str) -> None:
    post = PostFactory.create(status=start)
    with pytest.raises(InvalidTransition):
        services.unpublish(post)


def test_create_post_permissions_and_read_only_fields(
    api_client: APIClient,
    journalist: User,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    category = CategoryFactory.create(name="Campus News")
    payload: dict[str, Any] = {
        "type": Post.Type.ARTICLE,
        "title": "New Story",
        "author_byline": "Writer",
        "category": category.pk,
        "body": "<p>Hello world</p>",
        "status": Post.Status.PUBLISHED,
        "featured": True,
        "slug": "hacked-slug",
    }

    assert api_client.post(POSTS_URL, payload, format="json").status_code == 401
    site_admin = SiteAdminFactory.create()
    assert (
        auth_client(site_admin).post(POSTS_URL, payload, format="json").status_code
        == 403
    )

    resp = auth_client(journalist).post(POSTS_URL, payload, format="json")
    assert resp.status_code == 201
    assert resp.data["status"] == Post.Status.DRAFT
    assert resp.data["featured"] is False
    assert resp.data["slug"] == "new-story"
    assert resp.data["author"] == journalist.pk

    exec_resp = auth_client(executive).post(POSTS_URL, payload, format="json")
    assert exec_resp.status_code == 201


def test_cover_image_requires_cover_alt_text(
    journalist: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    image = make_image_upload("cover.jpg")
    resp = auth_client(journalist).post(
        POSTS_URL,
        {
            "type": Post.Type.ARTICLE,
            "title": "With Cover",
            "author_byline": "Writer",
            "body": "Body",
            "cover_image": image,
        },
        format="multipart",
    )
    assert resp.status_code == 400
    assert "cover_alt_text" in resp.json()["errors"]


def test_journalist_edit_lock_and_executive_override(
    journalist: User,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    other_journalist = JournalistFactory.create()
    post = PostFactory.create(author=journalist)

    assert (
        auth_client(other_journalist)
        .patch(post_detail_url(post.pk), {"title": "Hijack"}, format="json")
        .status_code
        == 404
    )

    assert (
        auth_client(journalist)
        .patch(post_detail_url(post.pk), {"title": "Draft Edit"}, format="json")
        .status_code
        == 200
    )

    assert (
        auth_client(journalist).post(post_action_url(post.pk, "submit")).status_code
        == 200
    )
    assert (
        auth_client(journalist)
        .patch(post_detail_url(post.pk), {"title": "Locked"}, format="json")
        .status_code
        == 403
    )

    assert (
        auth_client(executive)
        .patch(post_detail_url(post.pk), {"title": "Exec Edit"}, format="json")
        .status_code
        == 200
    )

    assert (
        auth_client(executive).post(post_action_url(post.pk, "send-back")).status_code
        == 200
    )
    assert (
        auth_client(journalist)
        .patch(post_detail_url(post.pk), {"title": "Editable Again"}, format="json")
        .status_code
        == 200
    )


def test_workflow_actions_and_conflicts(
    journalist: User,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    post = PostFactory.create(author=journalist)

    assert (
        auth_client(executive).post(post_action_url(post.pk, "unpublish")).status_code
        == 409
    )
    assert (
        auth_client(journalist).post(post_action_url(post.pk, "submit")).status_code
        == 200
    )
    assert (
        auth_client(journalist).post(post_action_url(post.pk, "publish")).status_code
        == 403
    )
    assert (
        auth_client(executive).post(post_action_url(post.pk, "publish")).status_code
        == 200
    )
    assert (
        auth_client(journalist).post(post_action_url(post.pk, "submit")).status_code
        == 409
    )
    assert (
        auth_client(executive).post(post_action_url(post.pk, "feature")).status_code
        == 200
    )
    post.refresh_from_db()
    assert post.featured is True

    assert (
        auth_client(journalist).post(post_action_url(post.pk, "unpublish")).status_code
        == 403
    )
    unpub_resp = auth_client(executive).post(post_action_url(post.pk, "unpublish"))
    assert unpub_resp.status_code == 200
    assert unpub_resp.data["status"] == Post.Status.SUBMITTED
    assert unpub_resp.data["featured"] is False


def test_soft_delete_and_restore(
    journalist: User,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    post = PostFactory.create(author=journalist)

    assert auth_client(journalist).delete(post_detail_url(post.pk)).status_code == 403
    assert auth_client(executive).delete(post_detail_url(post.pk)).status_code == 204
    assert Post.objects.filter(pk=post.pk).exists() is False

    assert (
        auth_client(journalist).post(post_action_url(post.pk, "restore")).status_code
        == 403
    )
    assert (
        auth_client(executive).post(post_action_url(post.pk, "restore")).status_code
        == 200
    )
    assert Post.objects.filter(pk=post.pk).exists() is True


def test_staff_filters(
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    cat = CategoryFactory.create(name="Literature")
    PostFactory.create(type=Post.Type.POEM, category=cat, featured=True)
    PostFactory.create(type=Post.Type.ARTICLE)

    resp = auth_client(executive).get(
        POSTS_URL,
        {"type": Post.Type.POEM, "category": str(cat.pk), "featured": "true"},
    )
    assert resp.status_code == 200
    assert resp.data["count"] == 1


def test_public_endpoints_only_show_published_non_deleted_posts(
    api_client: APIClient,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    cat = CategoryFactory.create(name="Poetry")
    draft = PostFactory.create(status=Post.Status.DRAFT, category=cat)
    submitted = PostFactory.create(status=Post.Status.SUBMITTED, category=cat)
    published = PostFactory.create(
        type=Post.Type.POEM, status=Post.Status.PUBLISHED, category=cat, featured=True
    )
    deleted = PostFactory.create(status=Post.Status.PUBLISHED, category=cat)
    deleted.soft_delete()

    list_resp = api_client.get(PUBLIC_POSTS_URL)
    assert list_resp.status_code == 200
    slugs = [item["slug"] for item in list_resp.data["results"]]
    assert slugs == [published.slug]

    assert api_client.get(public_post_detail_url(draft.slug)).status_code == 404
    assert api_client.get(public_post_detail_url(submitted.slug)).status_code == 404
    assert api_client.get(public_post_detail_url(deleted.slug)).status_code == 404
    assert api_client.get(public_post_detail_url(published.slug)).status_code == 200

    cat_resp = api_client.get(CATEGORIES_URL)
    assert cat_resp.status_code == 200
    assert len(cat_resp.data) == 1

    auth_client(executive).post(post_action_url(published.pk, "unpublish"))
    assert api_client.get(public_post_detail_url(published.slug)).status_code == 404


def test_media_upload_permissions_and_url(
    api_client: APIClient,
    journalist: User,
    executive: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    payload = {"file": make_image_upload("inline.jpg"), "alt_text": "Campus gate"}
    assert api_client.post(MEDIA_URL, payload, format="multipart").status_code == 401

    site_admin = SiteAdminFactory.create()
    assert (
        auth_client(site_admin)
        .post(
            MEDIA_URL,
            {"file": make_image_upload("inline2.jpg"), "alt_text": "Gate"},
            format="multipart",
        )
        .status_code
        == 403
    )

    resp = auth_client(journalist).post(
        MEDIA_URL,
        {"file": make_image_upload("inline3.jpg"), "alt_text": "Campus gate"},
        format="multipart",
    )
    assert resp.status_code == 201
    assert resp.data["uploaded_by"] == journalist.pk
    assert resp.data["url"].endswith(".jpg")
    assert "X-Amz-Signature" not in resp.data["url"]

    exec_resp = auth_client(executive).post(
        MEDIA_URL,
        {"file": make_image_upload("inline4.jpg"), "alt_text": "Library"},
        format="multipart",
    )
    assert exec_resp.status_code == 201


def test_media_requires_alt_text_and_valid_image(
    journalist: User,
    auth_client: Callable[[User], APIClient],
) -> None:
    missing_alt = auth_client(journalist).post(
        MEDIA_URL,
        {"file": make_image_upload("a.jpg"), "alt_text": "   "},
        format="multipart",
    )
    assert missing_alt.status_code == 400
    assert "alt_text" in missing_alt.json()["errors"]

    not_image = SimpleUploadedFile(
        "fake.jpg", b"not-an-image", content_type="image/jpeg"
    )
    bad_media = auth_client(journalist).post(
        MEDIA_URL,
        {"file": not_image, "alt_text": "Broken"},
        format="multipart",
    )
    assert bad_media.status_code == 400
    assert "file" in bad_media.json()["errors"]

    not_cover = SimpleUploadedFile(
        "bad.jpg", b"not-an-image", content_type="image/jpeg"
    )
    bad_post = auth_client(journalist).post(
        POSTS_URL,
        {
            "type": Post.Type.ARTICLE,
            "title": "Bad Cover",
            "author_byline": "Writer",
            "body": "Body",
            "cover_image": not_cover,
            "cover_alt_text": "Cover",
        },
        format="multipart",
    )
    assert bad_post.status_code == 400
    assert "cover_image" in bad_post.json()["errors"]


def test_image_upload_enforces_size_cap_and_resizes_wide_images(
    journalist: User,
    auth_client: Callable[[User], APIClient],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wide_media = make_image_upload("wide.jpg", size=(2400, 1200))
    media_resp = auth_client(journalist).post(
        MEDIA_URL,
        {"file": wide_media, "alt_text": "Wide photo"},
        format="multipart",
    )
    assert media_resp.status_code == 201
    saved_media = Media.objects.get(pk=media_resp.data["id"])
    with Image.open(saved_media.file.open("rb")) as img:
        assert img.width == 1600

    wide_cover = make_image_upload("cover.jpg", size=(2200, 1100))
    post_resp = auth_client(journalist).post(
        POSTS_URL,
        {
            "type": Post.Type.ARTICLE,
            "title": "Wide Cover",
            "author_byline": "Writer",
            "body": "Body",
            "cover_image": wide_cover,
            "cover_alt_text": "Wide cover",
        },
        format="multipart",
    )
    assert post_resp.status_code == 201
    assert "X-Amz-Signature" in post_resp.data["cover_image_url"]
    saved_post = Post.objects.get(pk=post_resp.data["id"])
    with Image.open(saved_post.cover_image.open("rb")) as img:
        assert img.width == 1600

    monkeypatch.setattr(settings, "MAX_IMAGE_UPLOAD_BYTES", 100)
    oversized = make_image_upload("big.jpg", size=(500, 500))
    cap_resp = auth_client(journalist).post(
        MEDIA_URL,
        {"file": oversized, "alt_text": "Too big"},
        format="multipart",
    )
    assert cap_resp.status_code == 400
    assert "file" in cap_resp.json()["errors"]
