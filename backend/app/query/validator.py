"""P5 — post-generation validation.

Code, not the prompt, enforces the hard rules: ≤3 sentences, no URL, no
performance claim, and a block id that is actually in the retrieved set.
"""

import re
from dataclasses import dataclass

from app.query.retriever import RetrievedChunk

URL_RE = re.compile(r"https?://|www\.|\.com\b|\.in\b", re.I)
PERF_RE = re.compile(
    # Explicit performance language. A bare "return(s)" is allowed only when it
    # is part of a benchmark name such as "NIFTY 500 Total Return Index"; "TRI"
    # never matches. Actual claims like "gave 18%", "returned 12%", or "12%
    # returns" are still rejected.
    r"\b(?:cagr|xirr|outperform(?:ed|s)?|beat the market|annualised return|"
    r"performance|profits?)\b"
    r"|\breturns?\b(?!\s+(?:index|tier))"
    r"|\b(?:gave|earned|generated|delivered|returned|produced)\s+"
    r"(?:me\s+)?(?:about\s+)?\d+(?:\.\d+)?\s*%"
    r"|\b\d+(?:\.\d+)?\s*%\s*returns?\b",
    re.I,
)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


@dataclass
class Validation:
    ok: bool
    reasons: list[str]
    sentence_count: int


def sentence_count(text: str) -> int:
    normalized = re.sub(r"\s+", " ", text.strip())
    return len([s for s in SENT_SPLIT.split(normalized) if s.strip()])


def validate(
    answer: str,
    block_id: str,
    chunks: list[RetrievedChunk],
    max_sentences: int,
) -> Validation:
    reasons: list[str] = []
    n = sentence_count(answer)

    if not answer.strip():
        reasons.append("empty_answer")
    if n > max_sentences:
        reasons.append(f"too_many_sentences:{n}")
    if URL_RE.search(answer):
        reasons.append("contains_url")
    if PERF_RE.search(answer):
        reasons.append("performance_claim")
    if block_id not in {c.id for c in chunks}:
        reasons.append("unknown_block_id")

    return Validation(ok=not reasons, reasons=reasons, sentence_count=n)
