import pytest
from django.core.files.storage import InMemoryStorage

from features.content.models import Media, Post


class SignedInMemoryStorage(InMemoryStorage):
    def url(self, name: str | None) -> str:
        return f"{super().url(name)}?X-Amz-Signature=test&X-Amz-Expires=3600"


@pytest.fixture(autouse=True)
def in_memory_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    cover_field = Post._meta.get_field("cover_image")
    monkeypatch.setattr(
        cover_field,
        "storage",
        SignedInMemoryStorage(base_url="/media/"),
    )
    media_field = Media._meta.get_field("file")
    monkeypatch.setattr(
        media_field,
        "storage",
        InMemoryStorage(base_url="/media/"),
    )
