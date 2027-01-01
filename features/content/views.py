from typing import Any

from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend  # type: ignore[import-untyped]
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet, ReadOnlyModelViewSet

from features.accounts.models import User
from features.content import services
from features.content.models import Category, Media, Post
from features.content.permissions import CanEditOrReadPost
from features.content.serializers import (
    CategorySerializer,
    MediaSerializer,
    PostSerializer,
)
from shared.permissions import (
    IsAuthorOrExecutive,
    IsExecutive,
    IsJournalistOrExecutive,
)


class PostViewSet(ModelViewSet[Post]):
    serializer_class = PostSerializer
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ("type", "category", "status", "featured")

    def get_queryset(self) -> QuerySet[Post]:
        if self.action == "restore":
            return Post.all_objects.select_related("category", "author")
        base = Post.objects.select_related("category", "author")
        user = self.request.user
        if not isinstance(user, User):
            return base.none()
        if user.role == User.Role.EXECUTIVE:
            return base
        return base.filter(author=user)

    def get_permissions(self) -> list[BasePermission]:
        if self.action in {
            "publish",
            "send_back",
            "unpublish",
            "feature",
            "unfeature",
            "destroy",
            "restore",
        }:
            return [IsExecutive()]
        if self.action == "submit":
            return [IsAuthorOrExecutive()]
        if self.action in {"retrieve", "update", "partial_update"}:
            return [CanEditOrReadPost()]
        return [IsJournalistOrExecutive()]

    def perform_create(self, serializer: Any) -> None:
        serializer.save(author=self.request.user)

    def perform_destroy(self, instance: Post) -> None:
        instance.soft_delete()

    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str | None = None) -> Response:
        post = services.submit(self.get_object())
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def publish(self, request: Request, pk: str | None = None) -> Response:
        post = services.publish(self.get_object())
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"], url_path="send-back")
    def send_back(self, request: Request, pk: str | None = None) -> Response:
        post = services.send_back(self.get_object())
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def unpublish(self, request: Request, pk: str | None = None) -> Response:
        post = services.unpublish(self.get_object())
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def feature(self, request: Request, pk: str | None = None) -> Response:
        post = self.get_object()
        post.featured = True
        post.save(update_fields=["featured"])
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def unfeature(self, request: Request, pk: str | None = None) -> Response:
        post = self.get_object()
        post.featured = False
        post.save(update_fields=["featured"])
        return Response(self.get_serializer(post).data)

    @action(detail=True, methods=["post"])
    def restore(self, request: Request, pk: str | None = None) -> Response:
        post = self.get_object()
        post.restore()
        return Response(self.get_serializer(post).data, status=status.HTTP_200_OK)


class MediaViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    GenericViewSet[Media],
):
    serializer_class = MediaSerializer
    permission_classes = (IsJournalistOrExecutive,)

    def get_queryset(self) -> QuerySet[Media]:
        return Media.objects.select_related("uploaded_by")

    def perform_create(self, serializer: Any) -> None:
        serializer.save(uploaded_by=self.request.user)


class PublicPostViewSet(ReadOnlyModelViewSet[Post]):
    permission_classes = (AllowAny,)
    serializer_class = PostSerializer
    lookup_field = "slug"
    filter_backends = (DjangoFilterBackend,)
    filterset_fields = ("type", "category__slug", "featured")

    def get_queryset(self) -> QuerySet[Post]:
        return Post.objects.filter(status=Post.Status.PUBLISHED).select_related(
            "category", "author"
        )


class PublicCategoryViewSet(ReadOnlyModelViewSet[Category]):
    permission_classes = (AllowAny,)
    serializer_class = CategorySerializer
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self) -> QuerySet[Category]:
        return Category.objects.all()
