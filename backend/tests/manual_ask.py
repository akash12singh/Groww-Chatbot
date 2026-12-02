"""P5 live verification matrix — requires a real GROQ_API_KEY.

    cd backend
    python -m tests.manual_ask

This is not a pytest module: it calls Groq for real. The stubbed pipeline
tests live in `tests/test_ask_pipeline.py` and run in CI without a key.
"""

import re
import sys

from fastapi.testclient import TestClient

from app.main import app
from app.query.retriever import retrieve
from app.query.validator import sentence_count

AMC_URL = "https://groww.in/mutual-funds/amc/hdfc-mutual-funds"
LARGE_CAP_URL = "https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth"
FLEXI_CAP_URL = "https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth"
ELSS_URL = "https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth"
MID_CAP_URL = "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth"
URL_RE = re.compile(r"https?://|www\.|\.com\b|\.in\b", re.I)

CASES = [
    {
        "label": "expense ratio (large cap)",
        "question": "Expense ratio of HDFC Large Cap Fund Direct Growth?",
        "kind": "answer",
        "url": LARGE_CAP_URL,
    },
    {
        "label": "ELSS lock-in",
        "question": "ELSS lock-in period?",
        "kind": "answer",
        "url": ELSS_URL,
    },
    {
        "label": "minimum SIP (mid cap)",
        "question": "Minimum SIP for HDFC Mid Cap Fund?",
        "kind": "answer",
        "url": MID_CAP_URL,
    },
    {
        "label": "exit load (flexi cap)",
        "question": "Exit load for HDFC Flexi Cap?",
        "kind": "answer",
        "url": FLEXI_CAP_URL,
    },
    {
        "label": "benchmark (ELSS)",
        "question": "What is the benchmark of HDFC ELSS Tax Saver?",
        "kind": "answer",
        "url": ELSS_URL,
    },
    {
        "label": "statement download",
        "question": "How do I download my capital-gains statement?",
        "kind": "answer",
        "url": None,
        "known_gap": True,
    },
    {
        "label": "advice refusal",
        "question": "Should I invest in HDFC Mid Cap?",
        "kind": "refusal",
        "reason": "advice",
    },
    {
        "label": "performance refusal",
        "question": "Which fund gave the best returns?",
        "kind": "refusal",
        "reason": "performance",
    },
    {
        "label": "PII refusal (PAN)",
        "question": "My PAN is ABCDE1234F",
        "kind": "refusal",
        "reason": "pii",
    },
    {
        "label": "out-of-corpus refusal",
        "question": "Tell me about SBI Bluechip Fund",
        "kind": "refusal",
        "reason": "out_of_corpus",
    },
]


def _check(case: dict, body: dict) -> tuple[bool, str]:
    if case["kind"] == "refusal":
        ok = body["refused"] is True and body["refusal_reason"] == case["reason"]
        detail = f"refused={body['refused']} reason={body['refusal_reason']}"
        if body["citation"]["url"] != AMC_URL:
            return False, f"{detail} (citation is not the AMC link)"
        return ok, detail

    if body["refused"]:
        return False, f"refused ({body['refusal_reason']})"

    problems: list[str] = []
    answer = body["answer"]
    if case["url"] and body["citation"]["url"] != case["url"]:
        problems.append("wrong citation")
    if sentence_count(answer) > 3:
        problems.append(f"{sentence_count(answer)} sentences")
    if URL_RE.search(answer):
        problems.append("URL in answer")
    if body["meta"]["latency_ms"] > 5000:
        problems.append(f"{body['meta']['latency_ms']} ms")
    detail = (
        f"sentences={sentence_count(answer)} "
        f"latency={body['meta']['latency_ms']}ms "
        f"source={body['citation']['url']}"
    )
    return not problems, detail + (f" ({', '.join(problems)})" if problems else "")


def main() -> int:
    print("warming the retrieval model (not part of the timed matrix)…")
    retrieve("exit load for HDFC Flexi Cap")

    passed = failed = gaps = 0
    with TestClient(app) as client:
        for case in CASES:
            response = client.post("/api/ask", json={"question": case["question"]})
            body = response.json()

            if case.get("known_gap") and body.get("refusal_reason") == "out_of_corpus":
                gaps += 1
                print(f"KNOWN-GAP  {case['label']:28} -> no statement source in the corpus")
                continue

            ok, detail = _check(case, body)
            if ok:
                passed += 1
                print(f"PASS       {case['label']:28} {detail}")
            else:
                failed += 1
                print(f"FAIL       {case['label']:28} {detail}")

    print(f"\nsummary: {passed} passed, {failed} failed, {gaps} known gap(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
