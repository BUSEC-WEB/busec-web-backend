from django.urls import URLPattern, URLResolver
from rest_framework.routers import SimpleRouter

from features.content.views import (
    MediaViewSet,
    PostViewSet,
    PublicCategoryViewSet,
    PublicPostViewSet,
)

app_name = "content"

router = SimpleRouter()
router.register("posts", PostViewSet, basename="post")
router.register("media", MediaViewSet, basename="media")
router.register("public/posts", PublicPostViewSet, basename="public-post")
router.register("categories", PublicCategoryViewSet, basename="category")

urlpatterns: list[URLResolver | URLPattern] = [*router.urls]
