"""P5 — PII scan.

Runs before logging, retrieval, or any third-party call. If anything matches,
the request is refused and the raw value never leaves this function.
"""

import re
from dataclasses import dataclass

PATTERNS: dict[str, re.Pattern] = {
    "pan": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "aadhaar": re.compile(r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b"),
    "phone": re.compile(r"\b(?:\+91[- ]?)?[6-9]\d{9}\b"),
    "otp": re.compile(r"\b(?:otp|one[- ]time password)\D{0,12}\d{4,8}\b", re.I),
    # `{0,20}` rather than `{0,10}`: "account number is 123..." is 11
    # non-digit characters after the keyword.
    "account": re.compile(r"\b(?:a/?c|account)\D{0,20}\d{9,18}\b", re.I),
}


@dataclass
class PiiResult:
    found: bool
    types: list[str]
    redacted: str


def scan(text: str) -> PiiResult:
    """Return whether PII was found, its types, and a redacted copy."""
    types: list[str] = []
    redacted = text
    for name, pattern in PATTERNS.items():
        if pattern.search(redacted):
            types.append(name)
            redacted = pattern.sub(f"[{name.upper()}_REDACTED]", redacted)
    return PiiResult(found=bool(types), types=types, redacted=redacted)
