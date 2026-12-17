import datetime
from typing import Any

from factory import Sequence  # type: ignore[import-not-found]
from factory.django import DjangoModelFactory, FileField  # type: ignore[import-not-found]

from features.magazine.models import MagazineIssue


class MagazineIssueFactory(DjangoModelFactory[MagazineIssue]):  # type: ignore[reportUntypedBaseClass]
    class Meta:  # type: ignore
        model = MagazineIssue

    title: str = Sequence(lambda n: f"Issue {n}")  # type: ignore[reportUnknownVariableType, reportUnknownLambdaType]
    cover: Any = FileField(filename="cover.jpg", data=b"cover")  # type: ignore[reportUnknownVariableType]
    issue_date = datetime.date(2026, 1, 1)
    description = "A test issue."
    pdf: Any = FileField(filename="issue.pdf", data=b"%PDF-1.4 test")  # type: ignore[reportUnknownVariableType]