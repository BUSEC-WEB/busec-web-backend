from django.urls import URLPattern, URLResolver
from rest_framework.routers import SimpleRouter  # type: ignore[import-not-found]

from .views import MagazineIssueViewSet

app_name = "magazine"

router = SimpleRouter()  # type: ignore[reportUnknownVariableType]
router.register("issues", MagazineIssueViewSet, basename="issue")  # type: ignore[arg-type]

urlpatterns: list[URLResolver | URLPattern] = [*router.urls]
