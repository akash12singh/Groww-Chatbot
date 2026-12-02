"""P5 — Pre-retrieval intent gate.

Refuse advice and performance questions before spending a retrieval or LLM
call. `capital gains statement` is whitelisted as factual before the
performance regex can match "gains".
"""

import re
from dataclasses import dataclass
from typing import Literal

Intent = Literal["factual", "advice", "performance", "out_of_scope"]

ADVICE = re.compile(
    r"\b(should i|shall i|is it (good|safe|worth)|buy|sell|hold|invest in|"
    r"recommend|suggest|better|best fund|which fund|worth it|good time|"
    r"my portfolio|allocate|switch)\b",
    re.I,
)
PERFORMANCE = re.compile(
    r"\b(returns?|cagr|xirr|profit|gain(ed)?|performance|outperform|"
    r"beat the market|how much.*(earn|make)|past performance)\b",
    re.I,
)
# "capital gains statement" is factual — whitelist before performance check.
STATEMENT_OK = re.compile(r"capital[- ]?gain(s)? statement", re.I)


@dataclass
class Verdict:
    intent: Intent
    matched: str | None = None


def classify(question: str) -> Verdict:
    q = question.strip()

    if STATEMENT_OK.search(q):
        return Verdict("factual")

    # Performance before advice: "Which fund gave the best returns?" contains
    # both "which fund" and "returns", but the P5 gate expects `performance`.
    # Both branches refuse, so the order only affects the refusal reason.
    match = PERFORMANCE.search(q)
    if match:
        return Verdict("performance", match.group(0))

    match = ADVICE.search(q)
    if match:
        return Verdict("advice", match.group(0))

    return Verdict("factual")
