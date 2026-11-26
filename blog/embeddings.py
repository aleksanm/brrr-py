from functools import cache
from typing import cast

from django.conf import settings
from voyageai.client import Client

MODEL = "voyage-4"  # 1024 dims, multilingual


@cache
def _client() -> Client:
    return Client(api_key=settings.VOYAGE_API_KEY)


def embed_documents(texts: list[str]) -> list[list[float]]:
    # voyageai types embeddings as float | int lists; ints only come back for
    # quantized output_dtype, which we don't request
    result = _client().embed(texts, model=MODEL, input_type="document")
    return cast(list[list[float]], result.embeddings)


def embed_query(text: str) -> list[float]:
    result = _client().embed([text], model=MODEL, input_type="query")
    return cast(list[float], result.embeddings[0])
