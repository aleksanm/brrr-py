from functools import partial

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import User

from .models import Category, Post
from .tasks import embed_post, notify_subscribers

SLUG_MAX_LENGTH = 50  # Post.slug
# slugs a post made on the site can't have: blog/urls.py routes /posts/new/ to the create form
RESERVED_SLUGS = {"new"}
# two authors can pick the same free slug at the same moment; the loser derives again
INSERT_ATTEMPTS = 3


def publish_post(post: Post) -> Post:
    with transaction.atomic():
        post.status = Post.Status.PUBLISHED
        post.published_at = timezone.now()
        post.save(update_fields=["status", "published_at", "updated_at"])
        transaction.on_commit(partial(notify_subscribers.delay, post.pk))
    return post


def _free_slug(title: str) -> str:
    """The title as a slug no post has yet: `hello`, then `hello-2`, `hello-3`..."""
    # slugify drops accents and other non-ASCII characters; a cut can leave a hyphen at the end
    base = slugify(title)[:SLUG_MAX_LENGTH].strip("-_") or "post"
    # one query for all candidates: each starts with this prefix, which leaves room for a 10 character suffix
    prefix = base[: SLUG_MAX_LENGTH - 10].rstrip("-_")
    taken = RESERVED_SLUGS | set(
        Post.objects.filter(slug__startswith=prefix).values_list("slug", flat=True)
    )
    if base not in taken:
        return base
    n = 2
    while True:
        suffix = f"-{n}"
        candidate = base[: SLUG_MAX_LENGTH - len(suffix)].rstrip("-_") + suffix
        if candidate not in taken:
            return candidate
        n += 1


def _insert_published(
    *, author: User, title: str, body: str, category: Category
) -> Post:
    for attempt in range(1, INSERT_ATTEMPTS + 1):
        try:
            # a savepoint, so a rejected insert doesn't break the outer transaction
            with transaction.atomic():
                return Post.objects.create(
                    title=title,
                    slug=_free_slug(title),
                    body=body,
                    author=author,
                    category=category,
                    status=Post.Status.PUBLISHED,
                    published_at=timezone.now(),
                )
        except IntegrityError:
            if attempt == INSERT_ATTEMPTS:
                raise
    raise AssertionError("unreachable")


def create_post(*, author: User, title: str, body: str, category: Category) -> Post:
    """Create a published post, as the site's create form does: the slug comes from the title,
    and the subscriber notification and the embedding are queued once the post is committed."""
    with transaction.atomic():
        post = _insert_published(
            author=author, title=title, body=body, category=category
        )
        transaction.on_commit(partial(notify_subscribers.delay, post.pk))
        transaction.on_commit(partial(embed_post.delay, post.pk))
    return post
