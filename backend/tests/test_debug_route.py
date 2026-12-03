"""P7 — `/api/debug/retrieve` observability tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

FLEXI_URL = "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _debug(client: TestClient, q: str):
    return client.get("/api/debug/retrieve", params={"q": q})


def test_known_query_returns_ranked_chunks(client: TestClient) -> None:
    response = _debug(client, "exit load HDFC Flexi Cap")

    assert response.status_code == 200
    body = response.json()
    assert body["scheme"] == "hdfc-flexi-cap"
    assert body["external_amc"] is None
    assert body["n"] == len(body["chunks"]) >= 1
    top = body["chunks"][0]
    assert top["attribute"] == "exit_load"
    assert top["source_url"] == FLEXI_URL
    assert top["score"] >= body["min_similarity"]
    assert top["id"] == "hdfc-flexi-cap::exit_load::0"


def test_external_amc_fails_closed(client: TestClient) -> None:
    response = _debug(client, "SBI Bluechip fund expense ratio")

    assert response.status_code == 200
    body = response.json()
    assert body["external_amc"] == "SBI"
    assert body["n"] == 0
    assert body["chunks"] == []


def test_pii_is_refused_and_not_echoed(client: TestClient) -> None:
    response = _debug(client, "My PAN is ABCDE1234F")

    assert response.status_code == 400
    assert "ABCDE1234F" not in response.text


def test_short_query_is_rejected(client: TestClient) -> None:
    assert _debug(client, "a").status_code == 422


def test_debug_logs_do_not_include_the_query(client: TestClient, monkeypatch) -> None:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        "app.routes.debug.log_stage",
        lambda rid, stage, **fields: calls.append((stage, fields)),
    )

    assert _debug(client, "exit load HDFC Flexi Cap").status_code == 200

    rendered = repr(calls).lower()
    assert "exit load" not in rendered
    assert "flexi" not in rendered
    assert any(stage == "debug_retrieve" for stage, _ in calls)


def test_index_failure_is_a_clean_503(client: TestClient, monkeypatch) -> None:
    def unavailable(_question: str):
        raise RuntimeError("index unavailable")

    monkeypatch.setattr("app.routes.debug.retriever.retrieve", unavailable)

    response = _debug(client, "exit load HDFC Flexi Cap")

    assert response.status_code == 503
    assert "index unavailable" in response.json()["detail"]
