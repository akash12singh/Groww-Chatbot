"""P4 — Deterministic citation resolution.

The model never sees or produces URLs (AD-3). It can only name a `block_id`
from the retrieved set; this module maps that id back to the chunk's own
metadata. An unknown id is an error, never a guessed link.
"""

from dataclasses import dataclass

from app.query.retriever import RetrievedChunk
from ingest.registry import BY_URL


@dataclass(frozen=True)
class Citation:
    label: str
    url: str


def resolve(block_id: str, retrieved: dict[str, RetrievedChunk]) -> Citation:
    """Map a model-chosen block id to its source. URL comes from metadata only."""
    if block_id not in retrieved:
        raise KeyError(f"block_id not in retrieved set: {block_id}")

    chunk = retrieved[block_id]
    if chunk.source_url not in BY_URL:
        raise ValueError(
            f"citation URL outside the allowlist for {block_id!r}: {chunk.source_url!r}"
        )
    return Citation(label=chunk.page_title, url=chunk.source_url)


def last_updated(*chunks: RetrievedChunk) -> str:
    """Latest fetch date among the cited chunks, as `YYYY-MM-DD`."""
    if not chunks:
        raise ValueError("last_updated() requires at least one cited chunk")
    return max(chunk.fetched_at for chunk in chunks)[:10]
