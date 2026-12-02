"""P5 — end-to-end `/api/ask` tests.

Generation is stubbed so the pipeline and guardrails can be verified without a
Groq key. The live Groq gate is tracked separately in the README.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.query.generator import Generation
from app.query.prompts import SYSTEM

AMC_URL = "https://groww.in/mutual-funds/amc/hdfc-mutual-funds"
LARGE_CAP_URL = "https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth"
FLEXI_CAP_URL = "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth"
ELSS_URL = "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth"
MID_CAP_URL = "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _ask(client: TestClient, question: str):
    return client.post("/api/ask", json={"question": question})


def test_prompt_renders_json_without_brace_error() -> None:
    rendered = SYSTEM.format(context="[id] fact")
    assert "[id] fact" in rendered
    assert '{"answer"' in rendered
    assert "{{" not in rendered


def test_advice_is_refused_before_retrieval(client: TestClient) -> None:
    body = _ask(client, "Should I invest in HDFC Mid Cap?").json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "advice"
    assert body["citation"]["url"] == AMC_URL
    assert body["meta"]["top_k"] == 0


def test_performance_is_refused_before_retrieval(client: TestClient) -> None:
    body = _ask(client, "Which fund gave the best returns?").json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "performance"
    assert body["citation"]["url"] == AMC_URL


def test_pii_is_refused(client: TestClient) -> None:
    body = _ask(client, "My PAN is ABCDE1234F").json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "pii"
    assert "ABCDE1234F" not in body["answer"]


def test_pii_is_not_logged(client: TestClient, monkeypatch) -> None:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        "app.routes.ask.log_stage",
        lambda rid, stage, **fields: calls.append((stage, fields)),
    )

    body = _ask(client, "My PAN is ABCDE1234F").json()

    assert body["refusal_reason"] == "pii"
    assert "ABCDE1234F" not in repr(calls)
    assert any(stage == "pii" for stage, _ in calls)
    assert any(stage == "refuse" for stage, _ in calls)


def test_unknown_amc_is_out_of_corpus(client: TestClient) -> None:
    body = _ask(client, "Tell me about SBI Bluechip Fund").json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "out_of_corpus"
    assert body["citation"]["url"] == AMC_URL


def test_statement_download_is_a_known_corpus_gap(client: TestClient) -> None:
    # None of the five allowlisted pages contains statement-download steps.
    # This test documents the current behaviour; update it if the corpus grows.
    body = _ask(client, "How do I download my capital-gains statement?").json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "out_of_corpus"


def test_factual_answer_gets_metadata_citation(client: TestClient, monkeypatch) -> None:
    def fake_generate(question, chunks, *, stricter=False):
        return Generation(
            answer="The expense ratio is 0.98% for the Direct plan.",
            block_id=chunks[0].id,
            confidence=0.9,
        )

    monkeypatch.setattr("app.routes.ask.generator.generate", fake_generate)

    response = _ask(client, "expense ratio of HDFC Large Cap Fund")
    body = response.json()

    assert response.status_code == 200
    assert body["refused"] is False
    assert "http" not in body["answer"].lower()
    assert body["citation"]["url"] == LARGE_CAP_URL
    assert body["last_updated"] == "2026-12-02"
    assert body["meta"]["top_k"] >= 1


@pytest.mark.parametrize(
    ("question", "expected_url"),
    [
        ("Expense ratio of HDFC Large Cap Fund Direct Growth?", LARGE_CAP_URL),
        ("ELSS lock-in period?", ELSS_URL),
        ("Minimum SIP for HDFC Mid Cap?", MID_CAP_URL),
        ("Exit load for HDFC Flexi Cap?", FLEXI_CAP_URL),
        ("Benchmark of HDFC ELSS Tax Saver?", ELSS_URL),
    ],
)
def test_all_factual_rows_resolve_to_their_source(
    client: TestClient,
    monkeypatch,
    question: str,
    expected_url: str,
) -> None:
    def fake_generate(question, chunks, *, stricter=False):
        return Generation(
            answer="A factual answer.",
            block_id=chunks[0].id,
            confidence=0.9,
        )

    monkeypatch.setattr("app.routes.ask.generator.generate", fake_generate)

    body = _ask(client, question).json()

    assert body["refused"] is False
    assert body["citation"]["url"] == expected_url
    assert body["last_updated"] == "2026-12-02"


def test_invalid_answer_is_repaired_once(client: TestClient, monkeypatch) -> None:
    calls: list[bool] = []

    def fake_generate(question, chunks, *, stricter=False):
        calls.append(stricter)
        if not stricter:
            return Generation(
                answer="One. Two. Three. Four.",
                block_id=chunks[0].id,
                confidence=0.4,
            )
        return Generation(
            answer="The expense ratio is 0.98%.",
            block_id=chunks[0].id,
            confidence=0.9,
            repaired=True,
        )

    monkeypatch.setattr("app.routes.ask.generator.generate", fake_generate)

    body = _ask(client, "expense ratio of HDFC Large Cap Fund").json()

    assert body["refused"] is False
    assert calls == [False, True]


def test_invalid_after_repair_is_low_confidence(client: TestClient, monkeypatch) -> None:
    def fake_generate(question, chunks, *, stricter=False):
        return Generation(
            answer="One. Two. Three. Four.",
            block_id=chunks[0].id,
            confidence=0.1,
        )

    monkeypatch.setattr("app.routes.ask.generator.generate", fake_generate)

    body = _ask(client, "expense ratio of HDFC Large Cap Fund").json()

    assert body["refused"] is True
    assert body["refusal_reason"] == "low_confidence"


def test_generation_failure_is_reported(client: TestClient, monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("no key")

    monkeypatch.setattr("app.routes.ask.generator.generate", boom)

    body = _ask(client, "expense ratio of HDFC Large Cap Fund").json()

    assert body["refused"] is True
    assert body["refusal_reason"] == "generation_error"
