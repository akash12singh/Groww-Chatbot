"""P5 — post-generation validator tests."""

from app.query.retriever import RetrievedChunk
from app.query.validator import sentence_count, validate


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
        "fetched_at": "2026-12-02T05:03:59+00:00",
        "score": 0.9,
    }
    data.update(overrides)
    return RetrievedChunk(**data)


CHUNK = _chunk()


def test_three_sentences_are_allowed() -> None:
    assert validate("A. B. C.", CHUNK.id, [CHUNK], 3).ok


def test_four_sentences_are_rejected() -> None:
    result = validate("A. B. C. D.", CHUNK.id, [CHUNK], 3)
    assert not result.ok
    assert "too_many_sentences:4" in result.reasons


def test_url_is_rejected() -> None:
    result = validate("See https://x.com", CHUNK.id, [CHUNK], 3)
    assert "contains_url" in result.reasons


def test_performance_claim_is_rejected() -> None:
    result = validate("It gave 18% CAGR.", CHUNK.id, [CHUNK], 3)
    assert "performance_claim" in result.reasons


def test_return_claim_is_rejected() -> None:
    result = validate("The fund returned 12% last year.", CHUNK.id, [CHUNK], 3)
    assert "performance_claim" in result.reasons


def test_percent_returns_phrase_is_rejected() -> None:
    result = validate("It gave up to 18% returns.", CHUNK.id, [CHUNK], 3)
    assert "performance_claim" in result.reasons


def test_total_return_index_benchmark_is_allowed() -> None:
    answer = "The benchmark is NIFTY 500 Total Return Index (NIFTY 500 TRI)."
    assert validate(answer, CHUNK.id, [CHUNK], 3).ok


def test_expense_ratio_is_allowed() -> None:
    assert validate("The expense ratio is 0.72%.", CHUNK.id, [CHUNK], 3).ok


def test_unknown_block_id_is_rejected() -> None:
    result = validate("The exit load is 1%.", "not-retrieved", [CHUNK], 3)
    assert "unknown_block_id" in result.reasons


def test_empty_answer_is_rejected() -> None:
    result = validate("   ", CHUNK.id, [CHUNK], 3)
    assert "empty_answer" in result.reasons


def test_sentence_count_handles_extra_whitespace() -> None:
    assert sentence_count("A.  B.\nC.") == 3
