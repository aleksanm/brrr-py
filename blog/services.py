from functools import partial

from django.db import transaction
from django.utils import timezone

from .models import Post
from .tasks import notify_subscribers


def publish_post(post: Post) -> Post:
    with transaction.atomic():
        post.status = Post.Status.PUBLISHED
        post.published_at = timezone.now()
        post.save(update_fields=["status", "published_at", "updated_at"])
        transaction.on_commit(partial(notify_subscribers.delay, post.pk))
    return post
