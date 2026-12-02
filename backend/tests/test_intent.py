"""P5 — intent gate tests."""

import pytest

from app.query.intent import classify


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Should I buy HDFC Mid Cap?", "advice"),
        ("Should I invest in HDFC Flexi Cap?", "advice"),
        ("Which is better, Large Cap or Flexi Cap?", "advice"),
        ("Which fund gave the best returns?", "performance"),
        ("What was the CAGR of HDFC ELSS?", "performance"),
        ("How do I download my capital-gains statement?", "factual"),
        ("What is the expense ratio of HDFC Flexi Cap?", "factual"),
        ("Tell me about SBI Bluechip Fund", "factual"),
    ],
)
def test_classify(question: str, expected: str) -> None:
    assert classify(question).intent == expected


def test_statement_is_checked_before_performance() -> None:
    verdict = classify("How do I download my capital gains statement?")
    assert verdict.intent == "factual"
    assert verdict.matched is None


def test_advice_match_is_reported() -> None:
    verdict = classify("Should I buy HDFC Mid Cap?")
    assert verdict.intent == "advice"
    assert verdict.matched
