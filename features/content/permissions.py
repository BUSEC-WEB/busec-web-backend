from typing import Any

from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.views import APIView

from features.accounts.models import User
from features.content.models import Post
from shared.permissions import IsAuthorOrExecutive


class CanEditOrReadPost(IsAuthorOrExecutive):
    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if not super().has_object_permission(request, view, obj):
            return False
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if isinstance(user, User) and user.role == User.Role.EXECUTIVE:
            return True
        return isinstance(obj, Post) and obj.status == Post.Status.DRAFT
