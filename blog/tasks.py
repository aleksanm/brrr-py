from celery import shared_task
from django.core.management import call_command

from .embeddings import embed_documents
from .models import Post


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def notify_subscribers(self, post_id):
    from .models import Post

    Post.objects.get(pk=post_id)
    # ... send emails, etc.
    call_command("manual_inspire", post_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def inspire(self) -> None:
    print("inspire")


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=5)
def embed_post(post_id) -> None:
    post = Post.objects.filter(pk=post_id).only("title", "body").first()
    if post is None:
        return
    vector = embed_documents([_text(post)])[0]
    Post.objects.filter(pk=post_id).update(embedding=vector)


@shared_task
def embed_missing_posts(batch_size=64) -> None:
    """Backfill in batches: one API call per 64 posts instead of 64 calls."""
    qs = Post.objects.filter(embedding__isnull=True).only("title", "body")
    while batch := list(qs[:batch_size]):
        vectors = embed_documents([_text(p) for p in batch])
        for post, vec in zip(batch, vectors):
            Post.objects.filter(pk=post.pk).update(embedding=vec)


def _text(post) -> str:
    return f"{post.title}\n\n{post.body}"[:8000]
