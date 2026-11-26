from functools import cache
from typing import NamedTuple

import anthropic
from django.conf import settings

from .models import Post
from .search import semantic_search

# MODEL = "claude-sonnet-5"
MODEL = "claude-haiku-4-5-20251001"


class Answer(NamedTuple):
    text: str
    posts: list[Post]


@cache
def _claude():
    return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


def ask(question: str) -> Answer:
    posts = list(semantic_search(question, limit=5))
    if not posts:
        return Answer("No embedded posts to search yet - run the backfill first.", [])

    context = "\n\n".join(
        f'<post id="{p.pk}" title="{p.title}">\n{p.body[:4000]}\n</post>' for p in posts
    )
    msg = _claude().messages.create(
        model=MODEL,
        max_tokens=4096,  # adaptive thinking is on by default; leave room for it
        system=(
            "Answer using only the posts provided. Cite post ids like [#12]. "
            "If the answer is not in the posts, say so."
        ),
        messages=[{"role": "user", "content": f"{context}\n\nQuestion: {question}"}],
    )
    # content may start with a thinking block, so don't index [0]
    text = "".join(b.text for b in msg.content if b.type == "text")
    if msg.stop_reason == "max_tokens":
        text += "\n\n[truncated]"
    return Answer(text, posts)
