"""P4 verification matrix — manual, real index.

    cd backend
    python -m tests.manual_retrieval

Not a pytest module: it needs the built Chroma index and the embedding model.
"""

from app.config import get_settings
from app.query.retriever import detect_external_amc, detect_scheme, retrieve

CASES = [
    ("expense ratio of HDFC Large Cap Fund", "hdfc-large-cap", "expense_ratio"),
    ("exit load for HDFC Flexi Cap", "hdfc-flexi-cap", "exit_load"),
    ("ELSS lock-in period", "hdfc-elss", "lock_in"),
    ("minimum SIP for HDFC Mid Cap", "hdfc-mid-cap", "min_sip"),
    ("benchmark of HDFC ELSS Tax Saver", "hdfc-elss", "benchmark"),
    ("how to download capital gains statement", None, "statement"),
]

OUT_OF_CORPUS = "SBI Bluechip fund details"


def main() -> int:
    settings = get_settings()
    passed = 0

    print(f"min_similarity = {settings.min_similarity}\n")
    for question, want_scheme, want_attr in CASES:
        results = retrieve(question)
        if not results:
            print(f"FAIL  {question!r:55} -> no chunks")
            continue

        top = results[0]
        scheme_ok = want_scheme is None or top.scheme == want_scheme
        attr_ok = top.attribute == want_attr
        score_ok = top.score >= settings.min_similarity
        ok = scheme_ok and attr_ok and score_ok
        passed += ok

        reasons = []
        if not scheme_ok:
            reasons.append(f"scheme={top.scheme}")
        if not attr_ok:
            reasons.append(f"attribute={top.attribute}")
        if not score_ok:
            reasons.append("below threshold")
        suffix = f"  ({', '.join(reasons)})" if reasons else ""
        print(f"{'PASS' if ok else 'FAIL'}  {question!r:55} -> {top.id}  "
              f"score={top.score:.3f}{suffix}")

    print(f"\n{passed}/{len(CASES)} cases passed (gate: >= 5)")

    # Out-of-corpus: the gate wants a top score below MIN_SIMILARITY. We go
    # further and return no chunks at all when another AMC is named, which is
    # the fail-closed behaviour P5 relies on.
    out_chunks = retrieve(OUT_OF_CORPUS)
    external = detect_external_amc(OUT_OF_CORPUS)
    if out_chunks:
        top = out_chunks[0]
        below = top.score < settings.min_similarity
        detail = f"{top.id}  score={top.score:.3f}"
    else:
        below = True
        detail = f"no chunks (external AMC: {external}; fail closed)"
    print(f"{'PASS' if below else 'FAIL'}  out-of-corpus {OUT_OF_CORPUS!r:36} -> {detail}")
    print(f"detect_scheme({OUT_OF_CORPUS!r}) = {detect_scheme(OUT_OF_CORPUS)!r}")
    return 0 if passed >= 5 and below else 1


if __name__ == "__main__":
    raise SystemExit(main())
