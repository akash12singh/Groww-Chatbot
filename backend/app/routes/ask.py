"""P5 — `/api/ask` orchestrator.

Order is deliberate: PII → intent → retrieval → generation → validation →
citation. Each stage is logged without raw question text.
"""

import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.config import get_settings
from app.logging_safe import log_stage
from app.query import citation, generator, intent, pii, retriever, validator
from ingest.registry import BY_SLUG

router = APIRouter()

_AMC = BY_SLUG["hdfc-amc"]
AMC_LINK = _AMC.url
AMC_TITLE = _AMC.title


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class CitationModel(BaseModel):
    label: str
    url: str


class Meta(BaseModel):
    intent: str
    top_k: int
    latency_ms: int


class AskResponse(BaseModel):
    answer: str
    citation: CitationModel
    last_updated: str
    refused: bool
    refusal_reason: str | None = None
    meta: Meta


REFUSALS = {
    "advice": (
        "I can only share factual scheme details, not investment advice. "
        "You can read the official scheme pages for facts like expense ratio and exit load."
    ),
    "performance": (
        "I don't provide or compare returns. Performance details are published in the "
        "official factsheet linked on the scheme page."
    ),
    "pii": (
        "I can't accept or store personal data such as PAN, Aadhaar, account numbers, "
        "OTPs, emails, or phone numbers. Please ask a factual scheme question instead."
    ),
    "out_of_corpus": (
        "That isn't covered by the official pages I use. I can answer factual questions "
        "about HDFC Mutual Fund schemes only."
    ),
    "low_confidence": (
        "I couldn't find a reliable answer on the official pages I cover."
    ),
    "generation_error": (
        "I couldn't reach the answering service just now. Please try again."
    ),
}


def _error_name(exc: BaseException) -> str:
    """Unwrap tenacity's RetryError so logs show the provider error class."""
    attempt = getattr(exc, "last_attempt", None)
    if attempt is not None:
        try:
            inner = attempt.exception()
        except Exception:
            inner = None
        if inner is not None:
            return type(inner).__name__
    return type(exc).__name__


@router.post("/api/ask", response_model=AskResponse)
def ask(req: AskRequest):
    t0 = time.perf_counter()
    rid = uuid.uuid4().hex[:12]
    settings = get_settings()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 1) PII — before logging or any external call.
    p = pii.scan(req.question)
    log_stage(rid, "pii", pii_types=p.types)
    if p.found:
        return _refusal("pii", rid, t0, today, intent="n/a")

    # 2) Intent gate — before retrieval.
    v = intent.classify(p.redacted)
    log_stage(rid, "intent", intent=v.intent, matched=v.matched)
    if v.intent in ("advice", "performance"):
        return _refusal(v.intent, rid, t0, today, intent=v.intent)

    # 3) Retrieval.
    chunks = retriever.retrieve(p.redacted)
    log_stage(
        rid,
        "retrieve",
        n=len(chunks),
        top=round(chunks[0].score, 3) if chunks else None,
    )
    if not chunks or chunks[0].score < settings.min_similarity:
        return _refusal("out_of_corpus", rid, t0, today, intent=v.intent)

    # 4) Generation (+ one repair attempt).
    by_id = {c.id: c for c in chunks}
    try:
        gen = generator.generate(p.redacted, chunks)
    except Exception as exc:  # no key / model unavailable / malformed response
        log_stage(rid, "generate", ok=False, error=_error_name(exc))
        return _refusal("generation_error", rid, t0, today, intent=v.intent)

    check = validator.validate(gen.answer, gen.block_id, chunks, settings.max_sentences)
    if not check.ok:
        log_stage(rid, "validate", ok=False, reasons=check.reasons, repaired=True)
        try:
            gen = generator.generate(p.redacted, chunks, stricter=True)
        except Exception as exc:
            log_stage(rid, "generate", ok=False, error=_error_name(exc))
            return _refusal("generation_error", rid, t0, today, intent=v.intent)
        check = validator.validate(
            gen.answer, gen.block_id, chunks, settings.max_sentences
        )

    log_stage(rid, "validate", ok=check.ok, reasons=check.reasons)
    if not check.ok:
        return _refusal("low_confidence", rid, t0, today, intent=v.intent)

    # 5) Citation — from metadata only (AD-3).
    cit = citation.resolve(gen.block_id, by_id)
    used = by_id[gen.block_id]

    return AskResponse(
        answer=gen.answer,
        citation=CitationModel(label=cit.label, url=cit.url),
        last_updated=citation.last_updated(used),
        refused=False,
        meta=Meta(
            intent=v.intent,
            top_k=len(chunks),
            latency_ms=int((time.perf_counter() - t0) * 1000),
        ),
    )


def _refusal(reason: str, rid: str, t0: float, today: str, intent: str) -> AskResponse:
    log_stage(rid, "refuse", reason=reason)
    return AskResponse(
        answer=REFUSALS[reason],
        citation=CitationModel(label=AMC_TITLE, url=AMC_LINK),
        last_updated=today,
        refused=True,
        refusal_reason=reason,
        meta=Meta(
            intent=intent,
            top_k=0,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        ),
    )
