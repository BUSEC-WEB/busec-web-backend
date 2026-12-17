from typing import Any, ClassVar, Protocol

from rest_framework import serializers  # type: ignore[import-not-found]

from .models import MagazineIssue

MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB, the magazine's own cap


class UploadedPDF(Protocol):
    size: int

    def read(self, size: int = -1) -> bytes: ...

    def seek(self, offset: int, whence: int = 0) -> int: ...


def validate_pdf(file: UploadedPDF) -> None:
    if file.size > MAX_PDF_BYTES:
        raise serializers.ValidationError("The PDF must be 25 MB or smaller.")
    header: bytes = file.read(5)
    file.seek(0)
    if header != b"%PDF-":
        raise serializers.ValidationError("The file must be a valid PDF.")


class MagazineIssueSerializer(serializers.ModelSerializer):  # type: ignore[reportUnknownBaseType]
    class Meta:
        model = MagazineIssue
        fields = (
            "id",
            "title",
            "cover",
            "issue_date",
            "description",
            "pdf",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")
        extra_kwargs: ClassVar[dict[str, Any]] = {"pdf": {"validators": [validate_pdf]}}
