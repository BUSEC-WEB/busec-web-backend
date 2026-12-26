import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from features.committee.factories import MemberFactory
from features.committee.models import Member
from features.committee.serializers import MemberSerializer

User = get_user_model()


def _make_upload(
    name: str = "photo.jpg", size: tuple[int, int] = (2400, 1200)
) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", size, color="blue").save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def _make_user(username: str, role: str):
    kwargs = {"username": username, "password": "Password123!"}
    if hasattr(User, "role"):
        kwargs["role"] = role
    return User.objects.create_user(**kwargs)


def test_bio_max_length():
    fields = {"name": "Ada", "position": "Editor", "tenure_year": 2025}

    valid = MemberSerializer(data={**fields, "bio": "x" * 500})
    assert valid.is_valid()

    too_long = MemberSerializer(data={**fields, "bio": "x" * 501})
    assert not too_long.is_valid()
    assert "bio" in too_long.errors


@pytest.mark.django_db
def test_member_model_default_ordering_and_tenure_label():
    m_old = MemberFactory(name="Zara", tenure_year=2024, display_order=1)
    m_new_b = MemberFactory(name="Bola", tenure_year=2025, display_order=2)
    m_new_a_2 = MemberFactory(name="Dayo", tenure_year=2025, display_order=1)
    m_new_a_1 = MemberFactory(name="Ada", tenure_year=2025, display_order=1)

    ordered_ids = list(Member.objects.values_list("id", flat=True))
    assert ordered_ids == [m_new_a_1.id, m_new_a_2.id, m_new_b.id, m_old.id]
    assert m_new_a_1.tenure_label == "2025/2026"
    assert m_old.tenure_label == "2024/2025"


@pytest.mark.django_db
def test_public_list_filter_by_tenure_year_and_years_endpoint():
    m_2024 = MemberFactory(name="Old Member", tenure_year=2024, display_order=0)
    m_2025 = MemberFactory(name="New Member", tenure_year=2025, display_order=0)

    client = APIClient()

    res = client.get(reverse("committee:member-list-create"))
    assert res.status_code == 200
    assert [row["id"] for row in res.data] == [m_2025.id, m_2024.id]
    assert res.data[0]["tenure_label"] == "2025/2026"

    filtered = client.get(
        reverse("committee:member-list-create"), {"tenure_year": 2024}
    )
    assert filtered.status_code == 200
    assert [row["id"] for row in filtered.data] == [m_2024.id]

    years_res = client.get(reverse("committee:member-years"))
    assert years_res.status_code == 200
    assert years_res.data["years"] == [2025, 2024]


@pytest.mark.django_db
def test_invalid_tenure_year_returns_400():
    response = APIClient().get(
        reverse("committee:member-list-create"),
        {"tenure_year": "not-a-year"},
    )
    assert response.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize("role", [None, "journalist", "site_admin"])
def test_non_executives_cannot_create_edit_or_delete(role):
    member = MemberFactory(tenure_year=2025)
    client = APIClient()
    if role is not None:
        client.force_authenticate(user=_make_user(f"user_{role}", role))

    create_res = client.post(
        reverse("committee:member-list-create"),
        {"name": "X", "position": "Y", "tenure_year": 2025},
        format="json",
    )
    patch_res = client.patch(
        reverse("committee:member-detail", args=[member.pk]),
        {"bio": "Updated"},
        format="json",
    )
    put_res = client.put(
        reverse("committee:member-detail", args=[member.pk]),
        {"name": "X", "position": "Y", "tenure_year": 2025},
        format="json",
    )
    delete_res = client.delete(reverse("committee:member-detail", args=[member.pk]))

    assert create_res.status_code in (401, 403)
    assert patch_res.status_code in (401, 403)
    assert put_res.status_code in (401, 403)
    assert delete_res.status_code in (401, 403)


@pytest.mark.django_db
def test_executive_can_create_edit_and_delete_with_photo_resize(monkeypatch):
    exec_user = _make_user("exec_user", "executive")
    client = APIClient()
    client.force_authenticate(user=exec_user)

    saved_uploads = {}

    def capture_save(storage, name, content, *args, **kwargs):
        content.seek(0)
        saved_uploads[name] = content.read()
        return name

    monkeypatch.setattr("django.core.files.storage.Storage.save", capture_save)

    payload = {
        "name": "Tunde",
        "position": "President",
        "tenure_year": 2025,
        "display_order": 0,
        "bio": "Short bio",
        "photo": _make_upload(),
    }
    res = client.post(
        reverse("committee:member-list-create"), payload, format="multipart"
    )
    assert res.status_code == 201
    member_id = res.data["id"]
    assert res.data["tenure_label"] == "2025/2026"
    assert len(saved_uploads) == 1
    saved_name, saved_content = next(iter(saved_uploads.items()))
    assert saved_name.replace("\\", "/").startswith("committee/")

    with Image.open(io.BytesIO(saved_content)) as saved_image:
        assert saved_image.size == (1600, 800)

    patch_res = client.patch(
        reverse("committee:member-detail", args=[member_id]),
        {"position": "Vice President"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.data["position"] == "Vice President"

    put_res = client.put(
        reverse("committee:member-detail", args=[member_id]),
        {
            "name": "Tunde",
            "position": "Treasurer",
            "tenure_year": 2025,
            "display_order": 0,
            "bio": "Updated bio",
        },
        format="json",
    )
    assert put_res.status_code == 200
    assert put_res.data["position"] == "Treasurer"

    del_res = client.delete(reverse("committee:member-detail", args=[member_id]))
    assert del_res.status_code == 204
