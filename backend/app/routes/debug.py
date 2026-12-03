"""P7 — observable retrieval endpoint for the demo.

Returns the raw P4 stage output (ranked chunks + scores) without calling the
LLM. The query is never logged; PII is refused before retrieval.
"""

import time
import uuid

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.config import get_settings
from app.logging_safe import log_stage
from app.query import pii, retriever

router = APIRouter(prefix="/api/debug", tags=["debug"])


class DebugChunk(BaseModel):
    id: str
    score: float
    scheme: str
    scheme_type: str
    attribute: str
    section: str
    source_url: str
    page_title: str
    fetched_at: str
    text: str


class DebugRetrieveResponse(BaseModel):
    query: str
    scheme: str | None
    external_amc: str | None
    min_similarity: float
    n: int
    chunks: list[DebugChunk]


@router.get("/retrieve", response_model=DebugRetrieveResponse)
def debug_retrieve(
    q: str = Query(
        min_length=2,
        max_length=500,
        description="Question to retrieve for",
    ),
):
    """Show exactly what P4 returns for a question, with no generation."""
    t0 = time.perf_counter()
    rid = uuid.uuid4().hex[:12]

    # Same PII rule as /api/ask: refuse before retrieval or any log line.
    p = pii.scan(q)
    log_stage(rid, "debug_pii", pii_types=p.types)
    if p.found:
        raise HTTPException(
            status_code=400,
            detail="PII is not accepted by this endpoint.",
        )

    scheme = retriever.detect_scheme(p.redacted)
    external = retriever.detect_external_amc(p.redacted)

    try:
        chunks = retriever.retrieve(p.redacted)
    except RuntimeError as exc:
        log_stage(rid, "debug_retrieve", ok=False, error="index_unavailable")
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    settings = get_settings()
    log_stage(
        rid,
        "debug_retrieve",
        n=len(chunks),
        top=round(chunks[0].score, 3) if chunks else None,
        ms=int((time.perf_counter() - t0) * 1000),
    )

    return DebugRetrieveResponse(
        query=p.redacted,
        scheme=scheme,
        external_amc=external,
        min_similarity=settings.min_similarity,
        n=len(chunks),
        chunks=[
            DebugChunk(
                id=chunk.id,
                score=round(chunk.score, 4),
                scheme=chunk.scheme,
                scheme_type=chunk.scheme_type,
                attribute=chunk.attribute,
                section=chunk.section,
                source_url=chunk.source_url,
                page_title=chunk.page_title,
                fetched_at=chunk.fetched_at,
                text=chunk.text,
            )
            for chunk in chunks
        ],
    )
