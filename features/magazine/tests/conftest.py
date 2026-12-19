import pytest  # type: ignore[import-not-found]
from django.core.files.storage import InMemoryStorage

from features.magazine.models import MagazineIssue


@pytest.fixture(autouse=True)  # type: ignore[misc]
def in_memory_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep uploads in memory so these tests need no running S3 or MinIO."""
    for name in ("cover", "pdf"):
        field = MagazineIssue._meta.get_field(name)
        monkeypatch.setattr(field, "storage", InMemoryStorage(base_url="/media/"))
