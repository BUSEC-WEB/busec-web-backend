"""Editorial workflow for posts (PRD §5.2).

    draft --submit--> submitted --publish--> published
      ^                   |  ^                   |
      |                   |  +----unpublish------+
      +---send_back-------+

Views call these functions instead of writing `status` directly, so the rules
live in one place. Who may call each step is enforced by the view's permission
classes (publishing is executive-only); these functions enforce *when*.
"""

from django.utils import timezone

from features.content.models import Post
from shared.exceptions import InvalidTransition


def submit(post: Post) -> Post:
    """A journalist hands a draft over for review."""
    return _move(post, Post.Status.DRAFT, Post.Status.SUBMITTED)


def publish(post: Post) -> Post:
    """An executive makes a submitted post public."""
    if post.status == Post.Status.SUBMITTED:
        post.publish_date = post.publish_date or timezone.now()
    return _move(post, Post.Status.SUBMITTED, Post.Status.PUBLISHED, "publish_date")


def send_back(post: Post) -> Post:
    """An executive returns a submitted post to its author as a draft."""
    return _move(post, Post.Status.SUBMITTED, Post.Status.DRAFT)


def unpublish(post: Post) -> Post:
    """An executive takes a published post down to submitted for review."""
    if post.status == Post.Status.PUBLISHED:
        post.featured = False
    return _move(post, Post.Status.PUBLISHED, Post.Status.SUBMITTED, "featured")


def _move(post: Post, expected_start: str, target: str, *also_save: str) -> Post:
    if post.status != expected_start:
        raise InvalidTransition(post.status, target)
    post.status = target
    post.save(update_fields=["status", *also_save])
    return post
