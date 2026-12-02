"""P4 — Retrieval.

Turns a natural-language question into ranked, attributable chunks:

1. detect the scheme (if the question names one) and filter by `scheme`
2. embed the question with the **same** model used at ingest
3. query Chroma for top-k, cosine similarity (`score = 1 - distance`)

No similarity threshold is applied here: P5 compares `chunks[0].score` to
`settings.min_similarity` and fails closed. Retrieval does add one
deterministic guard — a question naming another fund house returns no chunks,
because the corpus is HDFC-only — and that is documented at `EXTERNAL_AMCS`.

Run directly for an observable retrieval trace:

    python -m app.query.retriever "exit load for HDFC Flexi Cap"
"""

import re
from dataclasses import dataclass

from app.config import get_settings
from ingest.embedder import encode_query
from ingest.registry import BY_URL
from ingest.store import EMBEDDING_DIM, get_collection


@dataclass(frozen=True)
class RetrievedChunk:
    id: str
    text: str
    source_url: str
    page_title: str
    scheme: str
    scheme_type: str
    attribute: str
    section: str
    fetched_at: str
    score: float          # cosine similarity, 1 - distance


# Longer, scheme-specific aliases first; a type alias is the fallback.
SCHEME_ALIASES: dict[str, str] = {
    "hdfc large cap": "hdfc-large-cap",
    "hdfc flexi cap": "hdfc-flexi-cap",
    "hdfc equity fund": "hdfc-flexi-cap",   # the Flexi Cap page's URL slug
    "hdfc elss": "hdfc-elss",
    "hdfc tax saver": "hdfc-elss",
    "hdfc mid cap": "hdfc-mid-cap",
    "hdfc amc": "hdfc-amc",
}
TYPE_ALIASES: dict[str, str] = {
    "elss": "hdfc-elss",
    "flexi cap": "hdfc-flexi-cap",
    "large cap": "hdfc-large-cap",
    "mid cap": "hdfc-mid-cap",
}

# The corpus is HDFC-only. A question that names another fund house can never
# be answered from these five pages, so retrieval fails closed instead of
# returning a high-scoring HDFC chunk (AD-5). This is the explicit version of
# the architecture's "unknown schemes like SBI Bluechip" case: cosine alone
# does not separate them reliably ("SBI Bluechip expense ratio" scores 0.50
# against HDFC's expense-ratio chunk).
EXTERNAL_AMCS: dict[str, str] = {
    "sbi": "SBI",
    "icici": "ICICI Prudential",
    "axis": "Axis",
    "kotak": "Kotak",
    "nippon": "Nippon India",
    "uti": "UTI",
    "aditya birla": "Aditya Birla Sun Life",
    "franklin": "Franklin Templeton",
    "dsp": "DSP",
    "tata": "Tata",
    "mirae": "Mirae Asset",
    "parag parikh": "Parag Parikh",
    "ppfas": "PPFAS",
    "quant": "Quant",
    "motilal": "Motilal Oswal",
    "hsbc": "HSBC",
    "bandhan": "Bandhan",
    "canara": "Canara Robeco",
    "sundaram": "Sundaram",
    "invesco": "Invesco",
    "edelweiss": "Edelweiss",
    "navi": "Navi",
    "whiteoak": "WhiteOak",
    "jm financial": "JM Financial",
    "baroda": "Baroda BNP Paribas",
    "bajaj": "Bajaj Finserv",
    "helios": "Helios",
    "old bridge": "Old Bridge",
    "samco": "Samco",
    "360 one": "360 ONE",
}

_META_FIELDS = (
    "source_url",
    "page_title",
    "scheme",
    "scheme_type",
    "attribute",
    "section",
    "fetched_at",
)


def detect_scheme(question: str) -> str | None:
    """Resolve a scheme mentioned in the question to its chunk `scheme` key.

    Hyphens are normalised to spaces so "flexi-cap" and "flexi cap" behave
    identically.
    """
    q = " ".join(question.lower().replace("-", " ").replace("_", " ").split())
    for alias, slug in SCHEME_ALIASES.items():
        if alias in q:
            return slug
    for alias, slug in TYPE_ALIASES.items():
        if alias in q:
            return slug
    return None


def detect_external_amc(question: str) -> str | None:
    """Return the fund house named in the question if it is not HDFC."""
    q = " ".join(question.lower().replace("-", " ").split())
    for alias, name in EXTERNAL_AMCS.items():
        if re.search(rf"\b{re.escape(alias)}\b", q):
            return name
    return None


def _collection():
    """Open the collection and refuse an index built by another model.

    A model mismatch silently degrades retrieval (architecture §5.3), so it is
    better to fail loudly than to serve weak matches.
    """
    settings = get_settings()
    try:
        collection = get_collection()
    except Exception as exc:  # collection missing / store not built yet
        raise RuntimeError(
            "Chroma collection 'mf_faq' is unavailable — run "
            "`python -m ingest.store` first"
        ) from exc

    metadata = collection.metadata or {}
    if metadata.get("embedding_model") != settings.embedding_model:
        raise RuntimeError(
            "Embedding model mismatch: index built with "
            f"{metadata.get('embedding_model')!r}, queries use "
            f"{settings.embedding_model!r}. Rebuild with `python -m ingest.store`."
        )
    if metadata.get("dim") != EMBEDDING_DIM:
        raise RuntimeError(
            f"Index dimension {metadata.get('dim')!r} != expected {EMBEDDING_DIM}. "
            "Rebuild with `python -m ingest.store`."
        )
    return collection


def retrieve(question: str, top_k: int | None = None) -> list[RetrievedChunk]:
    """Return the top-k chunks for `question`, best first.

    Returns `[]` when the question names another fund house: there is no
    grounded answer to give, and an empty list is the fail-closed signal P5
    already handles (`if not chunks or chunks[0].score < min_similarity`).
    """
    settings = get_settings()
    k = top_k or settings.top_k
    scheme = detect_scheme(question)

    if detect_external_amc(question):
        return []

    query_kwargs = {
        "query_embeddings": [encode_query(question)],
        "n_results": k,
        "include": ["documents", "metadatas", "distances"],
    }
    if scheme:
        query_kwargs["where"] = {"scheme": {"$eq": scheme}}

    result = _collection().query(**query_kwargs)

    chunks: list[RetrievedChunk] = []
    for cid, doc, meta, dist in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        # A URL may only ever come from allowlisted metadata (AD-3).
        if meta.get("source_url") not in BY_URL:
            raise RuntimeError(
                f"chunk {cid!r} points outside the allowlist: {meta.get('source_url')!r}"
            )
        chunks.append(
            RetrievedChunk(
                id=cid,
                text=doc,
                score=1.0 - float(dist),
                **{field: meta[field] for field in _META_FIELDS},
            )
        )
    return chunks


if __name__ == "__main__":
    import sys

    question = " ".join(sys.argv[1:]).strip() or "exit load for HDFC Flexi Cap"
    settings = get_settings()
    matches = retrieve(question)

    print(f"question: {question}")
    print(f"scheme filter: {detect_scheme(question)}")
    print(f"external AMC: {detect_external_amc(question)}")
    print(f"min_similarity: {settings.min_similarity}")
    if not matches:
        print("no chunks returned (out of corpus / fail closed)")
    for rank, chunk in enumerate(matches, 1):
        flag = "above" if chunk.score >= settings.min_similarity else "below"
        print(
            f"{rank:2}. score={chunk.score:.3f} ({flag})  "
            f"{chunk.id:40} [{chunk.attribute}]  {chunk.source_url}"
        )
