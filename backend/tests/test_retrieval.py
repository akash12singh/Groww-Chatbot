"""P4 unit tests — no model load, no Chroma index required."""

import pytest

from app.query import citation
from app.query.retriever import (
    RetrievedChunk,
    detect_external_amc,
    detect_scheme,
)


def _chunk(**overrides) -> RetrievedChunk:
    data = {
        "id": "hdfc-flexi-cap::exit_load::0",
        "text": "Exit load of 1% if redeemed within 1 year.",
        "source_url": "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth",
        "page_title": "HDFC Flexi Cap Direct Plan Growth — Groww",
        "scheme": "hdfc-flexi-cap",
        "scheme_type": "flexi-cap",
        "attribute": "exit_load",
        "section": "Exit load",
        "fetched_at": "2026-12-02T05:03:59.689802+00:00",
        "score": 0.7,
    }
    data.update(overrides)
    return RetrievedChunk(**data)


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("expense ratio of HDFC Large Cap Fund", "hdfc-large-cap"),
        ("exit load for HDFC Flexi Cap", "hdfc-flexi-cap"),
        ("Tell me about HDFC Flexi-Cap", "hdfc-flexi-cap"),
        ("ELSS lock-in period", "hdfc-elss"),
        ("benchmark of HDFC ELSS Tax Saver", "hdfc-elss"),
        ("minimum SIP for HDFC Mid Cap", "hdfc-mid-cap"),
        ("What is the expense ratio?", None),
        ("Tell me about SBI Bluechip Fund", None),
    ],
)
def test_detect_scheme(question: str, expected: str | None) -> None:
    assert detect_scheme(question) == expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("SBI Bluechip fund details", "SBI"),
        ("What is the expense ratio of ICICI Prudential Bluechip?", "ICICI Prudential"),
        ("Kotak Flexicap benchmark", "Kotak"),
        ("HDFC Flexi Cap expense ratio", None),
        ("What is the expense ratio?", None),
        ("quantity of units", None),          # \bquant\b must not match "quantity"
        ("navigation help", None),            # \bnavi\b must not match "navigation"
    ],
)
def test_detect_external_amc(question: str, expected: str | None) -> None:
    assert detect_external_amc(question) == expected


def test_citation_comes_from_metadata() -> None:
    chunk = _chunk()
    resolved = citation.resolve(chunk.id, {chunk.id: chunk})
    assert resolved.label == chunk.page_title
    assert resolved.url == chunk.source_url


def test_citation_rejects_unknown_block() -> None:
    with pytest.raises(KeyError):
        citation.resolve("not-retrieved", {})


def test_citation_rejects_url_outside_allowlist() -> None:
    chunk = _chunk(source_url="https://example.com/not-groww")
    with pytest.raises(ValueError):
        citation.resolve(chunk.id, {chunk.id: chunk})


def test_last_updated_uses_the_latest_date() -> None:
    older = _chunk(id="a", fetched_at="2026-11-30T10:00:00+00:00")
    newer = _chunk(id="b", fetched_at="2026-12-02T05:03:59+00:00")
    assert citation.last_updated(older, newer) == "2026-12-02"


def test_last_updated_requires_a_chunk() -> None:
    with pytest.raises(ValueError):
        citation.last_updated()
