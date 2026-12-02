# MF FAQ Assistant — facts-only RAG demo

A facts-only FAQ assistant for **HDFC Mutual Fund** schemes, grounded in five
official Groww pages. Every answer carries one source link. No investment advice.

- Product requirements: [`../prd.md`](../prd.md)
- Design: [`../architecture.md`](../architecture.md)
- Build plan: [`../implementation.md`](../implementation.md)

## Status

**Phase P4 (retrieval) — implemented.**

| Phase | Scope | Status |
|-------|-------|--------|
| P0 | Skeleton, config, health endpoint | ✅ done |
| P1 | Loading (fetch + extract 5 URLs) | ✅ done |
| P2 | Chunking | ✅ done |
| P3 | Embedding + ChromaDB | ✅ done |
| P4 | Retrieval + citation | ✅ done |
| P5 | Generation + guardrails | ⬜ next |
| P6 | Chat UI | ⬜ |
| P7 | Tests + demo | ⬜ |

P0 verified on 2026-12-02: `/api/health` → `200`, `pytest` → `1 passed`, and a
missing `GROQ_API_KEY` fails at startup with a `ValidationError` naming the field.

## Layout

```
mf-faq/
├─ backend/
│  ├─ app/
│  │  ├─ __init__.py
│  │  ├─ config.py          # pydantic-settings, fail-fast on missing key
│  │  ├─ main.py            # FastAPI app + /api/health + lifespan check
│  │  ├─ routes/            # (P5) /api/ask
│  │  └─ query/             # (P4/P5) retriever, guards, generator
│  ├─ ingest/               # (P1+) registry, loader, extract, chunker, store
│  ├─ tests/
│  ├─ data/                 # generated artifacts (gitignored)
│  ├─ .env                  # local config (gitignored)
│  ├─ .env.example
│  └─ requirements.txt
└─ .gitignore
```

## Setup

Python 3.12 is required. The virtualenv lives at `backend/.venv`.

> On this machine Python 3.12.10 was installed per-user via winget, at
> `%LOCALAPPDATA%\Programs\Python\Python312`. If `python` is not on your PATH yet,
> open a new terminal or use `.venv\Scripts\python.exe` directly (all commands below
> work that way).

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configure secrets:

```powershell
copy .env.example .env
# then edit .env and set a real GROQ_API_KEY
```

## Run

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

Verify:

```powershell
curl.exe http://localhost:8000/api/health
```

Expected:

```json
{ "status": "ok", "model": "qwen/qwen3.8-27b", "embedding_model": "all-MiniLM-L6-v2" }
```

Interactive docs: http://localhost:8000/docs

Run the tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

## Phase P0 verification gate

- [x] `GET /api/health` → `200` with the configured model names.
- [x] `.env` loads through pydantic-settings.
- [x] A missing `GROQ_API_KEY` fails at **startup** with a clear
      `ValidationError` naming the field (see `app/main.py` lifespan), not on
      the first request.
- [ ] **P0-A: confirm the Groq model ID** — the PRD lists
      `qwen/qwen3.8-27b` and flags it as unverified. Run the check in
      `implementation.md` §3.4 once a real key is in place. If the ID is not
      available, update `GROQ_MODEL` here and in `.env`.

## Phase P1 — Loading

Three modules:

| File | Role |
|------|------|
| `ingest/registry.py` | Frozen 5-URL allowlist + scheme metadata (asserts exactly 5 unique URLs) |
| `ingest/loader.py` | Robots check, redirect containment, raw HTML cache, `data/manifest.json` |
| `ingest/extract.py` | Structured-first extraction (`props.pageProps` JSON + FAQ JSON-LD), DOM fallback |

Run:

```powershell
cd backend
.\.venv\Scripts\python.exe -m ingest.loader
.\.venv\Scripts\python.exe -m ingest.extract
```

Artifacts: `data/raw/*.html` (5), `data/extracted/*.json` (5), `data/manifest.json`.

### Phase P1 verification gate

- [x] Exactly five raw HTML files, one per allowlisted slug.
- [x] Every scheme page yields ≥ 8 blocks (actual: 19 each).
- [x] Each has expense ratio, exit load, minimum SIP, lock-in, riskometer,
      benchmark, NAV and AUM.
- [x] No nav/footer/app-download junk (`junk=[]` scan on all five pages).
- [x] ELSS lock-in extracted as **3 years**; non-ELSS as **No lock-in period**.
- [x] No link was followed outside the allowlist.

### Known corpus gap — statement download

None of the five allowlisted pages contains instructions for downloading a
capital-gains / account statement (grep for `statement` across all extracted
text returns nothing). PRD §14 expects an answer to
“How do I download my capital-gains statement?”.

Options: (a) accept an out-of-corpus refusal for that question, or (b) add one
Groww statement-help URL to the allowlist, which changes the approved corpus.
**Decision needed before P5.**

## Phase P2 — Chunking

`ingest/chunker.py` produces attribute-level chunks with stable IDs
(`<scheme>::<attribute>::<n>`) and the 7 metadata fields the retriever and
citation resolver depend on.

Run:

```powershell
cd backend
.\.venv\Scripts\python.exe -m ingest.chunker
```

Artifacts: `data/chunks/chunks.jsonl`, `data/chunks/version.json`.

Result: **83 chunks**, `corpus_version = 6d5039b5cc05`.

| Attribute | Chunks |
|-----------|--------|
| general | 21 |
| fund_details | 14 |
| expense_ratio / min_sip / nav / aum | 8 each |
| exit_load / lock_in / riskometer / benchmark | 4 each |
| statement | 0 *(corpus gap, see above)* |

### Phase P2 verification gate

- [x] 83 chunks, inside the 40–120 target.
- [x] All 83 IDs unique.
- [x] Every `source_url` is one of the five allowlisted URLs.
- [x] No chunk is missing metadata.
- [x] Token range 3–309 (median 18) — no single-word or wall-of-text chunks.
- [x] `data/chunks/version.json` carries a stable `corpus_version`.

> **Deviation:** chunker `MIN_TOKENS` is 3, not the 15 suggested in
> `implementation.md`. The P1 extractor emits concise fact blocks
> (“No lock-in period.” is 3 tokens), and a 15-token floor would have thrown
> away the most valuable chunks. Documented in `ingest/chunker.py`.

## Phase P3 — Embedding

| File | Role |
|------|------|
| `ingest/embedder.py` | `all-MiniLM-L6-v2`, loaded once per process, L2-normalised |
| `ingest/store.py` | Persistent Chroma collection `mf_faq`, idempotent rebuild |

Run:

```powershell
cd backend
.\.venv\Scripts\python.exe -m ingest.store
```

Result: **83 vectors × 384 dims**, collection metadata:

```json
{ "embedding_model": "all-MiniLM-L6-v2", "dim": 384,
  "corpus_version": "6d5039b5cc05", "built_at": "2026-12-02T05:16:29Z" }
```

### Phase P3 verification gate

- [x] `collection.count() == 83` (matches `chunks.jsonl`, no extras).
- [x] `metadata.embedding_model == "all-MiniLM-L6-v2"`, `dim == 384`.
- [x] Sampled metadata contains `source_url`, `page_title`, `scheme`,
      `attribute`, `fetched_at`.
- [x] Embedding dimension is 384.
- [x] Retrieval sanity (scheme-filtered top-1): 6/6 — expense ratio, exit load,
      lock-in, minimum SIP, benchmark, riskometer.

> **Design note — contextual embeddings.** Raw short chunks embedded poorly:
> “What is the exit load for HDFC Flexi Cap?” ranked a long FAQ chunk first
> (2/6 correct). The vector is now built from
> `page_title + section + text` while the **stored document stays the raw
> chunk**, so generation still receives clean facts. Measured 6/6 with
> enrichment vs 2/6 without.

> The first run downloads the model to `~/.cache/huggingface` (~90 MB); Windows
> symlink warnings from `huggingface_hub` are harmless.

## Phase P4 — Retrieval

| File | Role |
|------|------|
| `app/query/retriever.py` | Scheme detection, filtered top-k, `score = 1 - distance`, index-consistency checks |
| `app/query/citation.py` | `block_id` → `{label, url}` from metadata only (AD-3) |
| `tests/manual_retrieval.py` | P4 verification matrix against the real index |
| `tests/test_retrieval.py` | Fast unit tests (scheme/AMC detection, citation) |

Run the matrix:

```powershell
cd backend
.\.venv\Scripts\python.exe -m tests.manual_retrieval
```

Inspect a single query (stage observability):

```powershell
.\.venv\Scripts\python.exe -m app.query.retriever "exit load for HDFC Flexi Cap"
```

### Phase P4 verification gate

- [x] 5/6 matrix cases `PASS` (gate: ≥5). The sixth is the known
      statement-download corpus gap.
- [x] Every in-corpus top score is ≥ `MIN_SIMILARITY` (0.45): 0.895, 0.705,
      0.465, 0.780, 0.686.
- [x] A question naming a scheme returns that scheme (`top.scheme` matches).
- [x] `"SBI Bluechip fund details"` fails closed: **no chunks** are returned
      because another AMC is named. This is stronger than the gate's
      “top score below threshold” and is the AD-5 behaviour P5 relies on.
- [x] `pytest -q` → 21 passed.
- [x] Index model/dimension are checked on every retrieval; a mismatch raises
      instead of silently degrading.

> **Deviation — explicit unknown-AMC guard.** Cosine similarity alone did not
> reject unknown schemes reliably: both “SBI Bluechip fund details” (0.458)
> and “SBI Bluechip expense ratio” (0.503) ranked HDFC chunks above 0.45.
> Rather than lower/raise the threshold (forbidden by the phase spec), the
> retriever detects another fund house (`EXTERNAL_AMCS`) and returns `[]`.
> In-corpus queries are untouched. The guard list covers the major Indian AMCs;
> add to it as needed if the corpus ever expands.

## Next: P5 — Generation

1. Create `app/query/pii.py`, `intent.py`, `prompts.py`, `generator.py`,
   `validator.py`, `logging_safe.py`.
2. Wire `POST /api/ask`; apply `min_similarity` to `chunks[0].score`, generate
   from context only, validate ≤3 sentences + citation, then resolve the URL
   from metadata.
3. Gate: the PRD matrix answers all factual rows (except the statement gap),
   refuses advice/performance/PII/out-of-corpus, and never emits a URL in the
   answer text.

Do not crawl beyond the five URLs.
