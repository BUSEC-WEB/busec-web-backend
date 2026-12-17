import pytest  # pyright: ignore[reportMissingImports]
from django.core.files.uploadedfile import SimpleUploadedFile  # pyright: ignore[reportMissingImports,reportMissingModuleSource]
from rest_framework.exceptions import ValidationError  # pyright: ignore[reportUnknownVariableType, reportMissingImports]

from features.magazine.serializers import MAX_PDF_BYTES, validate_pdf  # pyright: ignore[reportUnknownVariableType]


def test_accepts_a_pdf():
    validate_pdf(SimpleUploadedFile("a.pdf", b"%PDF-1.4 test"))  # pyright: ignore[reportArgumentType]


def test_rejects_a_file_that_is_not_a_pdf():
    with pytest.raises(ValidationError):
        validate_pdf(SimpleUploadedFile("a.pdf", b"not a pdf"))  # pyright: ignore[reportArgumentType]


def test_rejects_a_pdf_over_25_mb():
    big = SimpleUploadedFile("a.pdf", b"%PDF-" + b"0" * MAX_PDF_BYTES)
    with pytest.raises(ValidationError):
        validate_pdf(big)  # type: ignore
