import pytest  # type: ignore[import-not-found]
from django.core.files.storage import InMemoryStorage

from features.magazine.models import MagazineIssue


class SignedInMemoryStorage(InMemoryStorage):
    def url(self, name: str) -> str:  # type: ignore
        return f"{super().url(name)}?X-Amz-Signature=test&X-Amz-Expires=3600"


@pytest.fixture(autouse=True)
def in_memory_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("cover", "pdf"):
        field = MagazineIssue._meta.get_field(name)
        monkeypatch.setattr(
            field,
            "storage",
            SignedInMemoryStorage(base_url="/media/"),
        )
