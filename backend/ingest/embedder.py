"""P3 — Embedding.

Loads `all-MiniLM-L6-v2` once per process and encodes text with L2
normalisation, so cosine similarity in ChromaDB is a plain dot product.

The SAME model instance is used for ingest and query (architecture §5.3);
a mismatch silently degrades retrieval, so the model name is written into the
collection metadata and checked by later phases.
"""

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config import get_settings


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    """Load once per process. Used by both ingest and query."""
    settings = get_settings()
    print(f"[embed] loading model: {settings.embedding_model}")
    return SentenceTransformer(settings.embedding_model)


def encode_passages(texts: list[str]) -> list[list[float]]:
    vectors = get_model().encode(
        texts,
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=len(texts) > 16,
    )
    return vectors.tolist()


def encode_query(text: str) -> list[float]:
    return get_model().encode([text], normalize_embeddings=True)[0].tolist()
