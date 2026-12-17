from typing import Any, cast

from django.db.models import QuerySet  # type: ignore[import-not-found]
from rest_framework import viewsets  # type: ignore[import-not-found]
from rest_framework.decorators import action  # type: ignore[import-not-found]
from rest_framework.permissions import AllowAny  # type: ignore[import-not-found]
from rest_framework.response import Response  # type: ignore[import-not-found]

from shared.permissions import IsExecutive

from .models import MagazineIssue
from .serializers import MagazineIssueSerializer


class MagazineIssueViewSet(viewsets.ModelViewSet):  # type: ignore[type-arg, import-not-found]
    serializer_class = MagazineIssueSerializer

    def get_queryset(self) -> QuerySet[MagazineIssue]:
        # `objects` hides soft-deleted issues. Restore is the one action
        # that needs to find them.
        if self.action == "restore":
            return cast(
                QuerySet[MagazineIssue],
                MagazineIssue.all_objects.deleted(),  # type: ignore[attr-defined]
            )
        return MagazineIssue.objects.all()

    def get_permissions(self) -> list[Any]:
        # Readers can browse the archive; everything else is executive-only.
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsExecutive()]

    def perform_destroy(self, instance: MagazineIssue) -> None:
        instance.soft_delete()

    @cast(Any, action)(detail=True, methods=["post"])
    def restore(self, request: Any, pk: Any = None) -> Any:
        issue = cast(MagazineIssue, self.get_object())
        issue.restore()
        data = cast(dict[str, Any], self.get_serializer(issue).data)
        return Response(data)
