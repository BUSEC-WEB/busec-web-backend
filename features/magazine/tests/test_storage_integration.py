# pyright: reportMissingImports=false, reportMissingModuleSource=false
# pyright: reportUnknownVariableType=false, reportUnknownArgumentType=false
# pyright: reportUnknownParameterType=false, reportUntypedFunctionDecorator=false

"""Integration tests: these upload to the real S3-compatible storage (MinIO).

The rest of the magazine tests keep files in memory; this module does not.
"""

import urllib.request
from collections.abc import Iterator

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from features.accounts.factories import ExecutiveFactory
from features.magazine.models import MagazineIssue

pytestmark = pytest.mark.django_db

URL = "/api/v1/magazine/issues/"
COVER_BYTES = b"integration-cover"
PDF_BYTES = b"%PDF-1.4 integration test"


@pytest.fixture(autouse=True)
def in_memory_storage() -> None:
    """Overrides the fixture of the same name in conftest.py, so this module
    keeps the real storage."""


def executive_client() -> APIClient:
    client = APIClient()
    client.force_authenticate(user=ExecutiveFactory.create())
    return client


@pytest.fixture
def uploaded_issue() -> Iterator[MagazineIssue]:
    """Create an issue through the API, then remove its files from MinIO."""
    response = executive_client().post(
        URL,
        {
            "title": "Integration issue",
            "issue_date": "2026-03-01",
            "description": "Real upload",
            "cover": SimpleUploadedFile(
                "cover.jpg", COVER_BYTES, content_type="image/jpeg"
            ),
            "pdf": SimpleUploadedFile(
                "issue.pdf", PDF_BYTES, content_type="application/pdf"
            ),
        },
        format="multipart",
    )
    assert response.status_code == 201
    issue = MagazineIssue.all_objects.get(pk=response.json()["id"])
    yield issue
    issue.cover.delete(save=False)
    issue.pdf.delete(save=False)


def test_upload_stores_both_files_in_minio(uploaded_issue: MagazineIssue) -> None:
    for field, expected in (
        (uploaded_issue.cover, COVER_BYTES),
        (uploaded_issue.pdf, PDF_BYTES),
    ):
        name = field.name
        assert name is not None
        assert field.storage.exists(name)
        with field.storage.open(name) as stored:
            assert stored.read() == expected


def test_api_returns_signed_urls_that_download_the_files(
    uploaded_issue: MagazineIssue,
) -> None:
    response = APIClient().get(f"{URL}{uploaded_issue.pk}/")
    assert response.status_code == 200
    body = response.json()
    assert "X-Amz-Signature" in body["cover"]
    assert "X-Amz-Signature" in body["pdf"]
    with urllib.request.urlopen(body["pdf"]) as download:
        assert download.read() == PDF_BYTES


def test_soft_delete_keeps_the_files_in_storage(uploaded_issue: MagazineIssue) -> None:
    response = executive_client().delete(f"{URL}{uploaded_issue.pk}/")
    assert response.status_code == 204
    pdf_name = uploaded_issue.pdf.name
    cover_name = uploaded_issue.cover.name
    assert pdf_name is not None
    assert cover_name is not None
    assert uploaded_issue.pdf.storage.exists(pdf_name)
    assert uploaded_issue.cover.storage.exists(cover_name)
