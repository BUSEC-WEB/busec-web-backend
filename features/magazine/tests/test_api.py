# pyright: reportMissingImports=false, reportMissingModuleSource=false
# pyright: reportUnknownVariableType=false, reportUnknownParameterType=false
# pyright: reportUnknownArgumentType=false, reportUntypedFunctionDecorator=false
# pyright: reportUnknownLambdaType=false, reportMissingTypeArgument=false

import datetime
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from features.accounts.factories import (
    ExecutiveFactory,
    JournalistFactory,
    SiteAdminFactory,
)
from features.magazine.factories import MagazineIssueFactory
from features.magazine.models import MagazineIssue

pytestmark = pytest.mark.django_db

URL = "/api/v1/magazine/issues/"

USERS = {
    "journalist": JournalistFactory,
    "executive": ExecutiveFactory,
    "site_admin": SiteAdminFactory,
}


def make_client(role: str) -> APIClient:
    client = APIClient()
    if role != "reader":
        client.force_authenticate(user=USERS[role].create())
    return client


def payload(pdf_bytes: bytes = b"%PDF-1.4 test") -> dict:
    return {
        "title": "New issue",
        "issue_date": "2026-02-01",
        "description": "Hello",
        "cover": SimpleUploadedFile("c.jpg", b"img", content_type="image/jpeg"),
        "pdf": SimpleUploadedFile("i.pdf", pdf_bytes, content_type="application/pdf"),
    }


# Reading is public


def test_reader_can_list_newest_first() -> None:
    MagazineIssueFactory.create(title="Old", issue_date=datetime.date(2025, 1, 1))
    MagazineIssueFactory.create(title="New", issue_date=datetime.date(2026, 1, 1))
    response = APIClient().get(URL)
    assert response.status_code == 200
    data = response.json()
    results = data["results"]
    assert [i["title"] for i in results] == ["New", "Old"]


def test_reader_can_retrieve_an_issue() -> None:
    issue = MagazineIssueFactory.create()
    assert APIClient().get(f"{URL}{issue.pk}/").status_code == 200


def test_deleted_issue_is_hidden_from_the_public() -> None:
    issue = MagazineIssueFactory.create()
    issue.soft_delete()
    assert APIClient().get(f"{URL}{issue.pk}/").status_code == 404


# Create: executive only


@pytest.mark.parametrize(
    ("role", "expected"),
    [("reader", 401), ("journalist", 403), ("site_admin", 403), ("executive", 201)],
    ids=lambda v: str(v),
)
def test_create_issue(role: str, expected: int) -> None:
    response = make_client(role).post(URL, payload(), format="multipart")
    assert response.status_code == expected


def test_create_rejects_a_non_pdf() -> None:
    response = make_client("executive").post(
        URL, payload(b"not a pdf"), format="multipart"
    )
    assert response.status_code == 400


# Edit: executive only


@pytest.mark.parametrize(
    ("role", "expected"),
    [("reader", 401), ("journalist", 403), ("site_admin", 403), ("executive", 200)],
    ids=lambda v: str(v),
)
def test_edit_issue(role: str, expected: int) -> None:
    issue = MagazineIssueFactory.create()
    response = make_client(role).patch(f"{URL}{issue.pk}/", {"title": "Changed"})
    assert response.status_code == expected


# Delete: executive only, and it is a soft delete


@pytest.mark.parametrize(
    ("role", "expected"),
    [("reader", 401), ("journalist", 403), ("site_admin", 403), ("executive", 204)],
    ids=lambda v: str(v),
)
def test_delete_issue(role: str, expected: int) -> None:
    issue = MagazineIssueFactory.create()
    response = make_client(role).delete(f"{URL}{issue.pk}/")
    assert response.status_code == expected


def test_delete_keeps_the_row() -> None:
    issue = MagazineIssueFactory.create()
    make_client("executive").delete(f"{URL}{issue.pk}/")
    # The row is hidden from the default manager due to soft deletion (not actually removed from the database)
    assert not MagazineIssue.objects.filter(pk=issue.pk).exists()
    assert MagazineIssue.all_objects.filter(pk=issue.pk).exists()


# Restore: executive only


@pytest.mark.parametrize(
    ("role", "expected"),
    [("reader", 401), ("journalist", 403), ("site_admin", 403), ("executive", 200)],
    ids=lambda v: str(v),
)
def test_restore_issue(role: str, expected: int) -> None:
    issue = MagazineIssueFactory.create()
    issue.soft_delete()
    response = make_client(role).post(f"{URL}{issue.pk}/restore/")
    assert response.status_code == expected


def test_restore_brings_the_issue_back() -> None:
    issue = MagazineIssueFactory.create()
    issue.soft_delete()
    make_client("executive").post(f"{URL}{issue.pk}/restore/")
    assert MagazineIssue.objects.filter(pk=issue.pk).exists()


# This regression test checks the anonymous API response for signed URLs
def test_issue_serializes_signed_cover_and_pdf_urls() -> None:
    issue = MagazineIssueFactory.create()
    response = APIClient().get(f"{URL}{issue.pk}/")

    assert response.status_code == 200
    data = response.json()

    for field in ("cover", "pdf"):
        query = parse_qs(urlparse(data[field]).query)
        assert "X-Amz-Signature" in query
        assert query["X-Amz-Expires"] == ["3600"]
