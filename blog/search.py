from django.contrib.postgres.search import SearchHeadline, SearchQuery, SearchRank
from django.db.models import F, QuerySet
from pgvector.django import CosineDistance

from .embeddings import embed_query
from .models import Post

CONFIG = "simple_unaccent"


def semantic_search(q: str, limit: int = 10) -> QuerySet[Post, Post]:
    qvec: list[float] = embed_query(q)
    return (
        Post.objects.filter(status=Post.Status.PUBLISHED, embedding__isnull=False)
        .annotate(distance=CosineDistance("embedding", qvec))
        .order_by("distance")[:limit]
    )


def search_posts(q: str) -> QuerySet[Post, Post]:
    query = SearchQuery(q, search_type="websearch", config=CONFIG)
    return (
        Post.objects.filter(status=Post.Status.PUBLISHED, search_vector=query)
        .annotate(
            rank=SearchRank(F("search_vector"), query),
            headline=SearchHeadline(
                "body",
                query,
                config=CONFIG,
                start_sel="<mark>",
                stop_sel="</mark>",
                max_words=30,
            ),
        )
        .order_by("-rank")
    )
