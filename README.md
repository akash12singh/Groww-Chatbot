# MF FAQ Assistant — facts-only RAG demo

A facts-only FAQ assistant for **HDFC Mutual Fund** schemes, grounded in five
official Groww pages. Every answer carries one source link. No investment advice.

- Product requirements: [`../prd.md`](../prd.md)
- Design: [`../architecture.md`](../architecture.md)
- Build plan: [`../implementation.md`](../implementation.md)
- Demo script: [`DEMO.md`](DEMO.md)

## Live demo

- **App:** https://groww-chatbot-two.vercel.app
- **API:** https://groww-chatbot-qydr.onrender.com
- **Health:** https://groww-chatbot-qydr.onrender.com/api/health

The frontend runs on Vercel and proxies `/api/*` to the Render service through
the `BACKEND_URL` rewrite in `frontend/next.config.ts`. The backend runs FastAPI
on Render's native Python runtime; the embedding model is vendored under
`backend/models/all-MiniLM-L6-v2`, so the build never downloads from Hugging
Face.

> The Render instance sleeps when idle. The first request after a pause can take
> 30–60 seconds, so open the app once before demoing.

## Status

**All phases implemented. One PRD row remains a documented corpus gap.**

| Phase | Scope | Status |
|-------|-------|--------|
| P0 | Skeleton, config, health endpoint | ✅ done |
| P1 | Loading (fetch + extract 5 URLs) | ✅ done |
| P2 | Chunking | ✅ done |
| P3 | Embedding + ChromaDB | ✅ done |
| P4 | Retrieval + citation | ✅ done |
| P5 | Generation + guardrails | ✅ done · live gate passed |
| P6 | Chat UI | ✅ done · live-verified |
| P7 | Tests + demo | ✅ done · 9/10 PRD rows + known gap |

P0 verified on 2026-12-02: `/api/health` → `200`, `pytest` → `1 passed`, and a
missing `GROQ_API_KEY` fails at startup with a `ValidationError` naming the field.

## Architecture summary

Five stages, each separately runnable and observable:

```
five allowlisted Groww URLs
  │
  ├─ Loading      ingest/loader.py + ingest/extract.py
  │               robots/redirect guards → data/raw, data/extracted
  ├─ Chunking     ingest/chunker.py
  │               attribute-aware chunks → data/chunks/chunks.jsonl (83)
  ├─ Embedding    ingest/embedder.py + ingest/store.py
  │               all-MiniLM-L6-v2 → Chroma collection mf_faq (83 × 384)
  ├─ Retrieval    app/query/retriever.py
  │               scheme detection + top-k + score = 1 - distance
  └─ Generation   app/query/generator.py
                  Groq qwen/qwen3.8-27b, context-only, JSON output
                        │
                        ▼
   Guardrails: PII → intent → validator → deterministic citation
                        │
                        ▼
   API: app/routes/ask.py  →  UI: frontend ChatShell
```

`/api/debug/retrieve?q=…` exposes the raw retrieval stage for the demo without
calling the LLM. Citations are resolved from chunk metadata only; the model
never sees or emits a URL.

## Layout

```
mf-faq/
├─ backend/
│  ├─ app/
│  │  ├─ __init__.py
│  │  ├─ config.py          # pydantic-settings, fail-fast on missing key
│  │  ├─ main.py            # FastAPI app + /api/health + lifespan check
│  │  ├─ logging_safe.py    # structured, PII-free stage logs
│  │  ├─ routes/            # /api/ask + /api/debug/retrieve
│  │  └─ query/             # retriever, PII/intent/validator, generator
│  ├─ ingest/               # (P1+) registry, loader, extract, chunker, store
│  ├─ tests/
│  ├─ data/                 # generated artifacts (gitignored)
│  ├─ .env                  # local config (gitignored)
│  ├─ .env.example
│  └─ requirements.txt
├─ frontend/
│  ├─ app/                  # Next.js App Router page + global styles
│  ├─ components/           # chat shell, answer card, examples, composer
│  ├─ lib/                  # shared types + /api/ask client
│  └─ next.config.ts        # /api proxy to FastAPI
├─ DEMO.md                  # 3–5 minute demo script + PRD matrix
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

Install the frontend once:

```powershell
cd frontend
npm.cmd install
```

> Use `npm.cmd` on this machine: PowerShell execution policy blocks the
> `npm.ps1` shim.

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

In a second terminal, run the chat UI:

```powershell
cd frontend
npm.cmd run dev
```

Open http://localhost:3000. Next.js proxies `/api/*` to FastAPI on port 8000.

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
- [x] **P0-A: model ID confirmed live** — `models.list()` returned 11 models
      including `qwen/qwen3.8-27b`, and a JSON chat completion succeeded
      (2026-12-03). The model is also listed on the official Groq models page.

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
- [x] `pytest -q` → 21 passed at P4 (full suite is now 62).
- [x] Index model/dimension are checked on every retrieval; a mismatch raises
      instead of silently degrading.

> **Deviation — explicit unknown-AMC guard.** Cosine similarity alone did not
> reject unknown schemes reliably: both “SBI Bluechip fund details” (0.458)
> and “SBI Bluechip expense ratio” (0.503) ranked HDFC chunks above 0.45.
> Rather than lower/raise the threshold (forbidden by the phase spec), the
> retriever detects another fund house (`EXTERNAL_AMCS`) and returns `[]`.
> In-corpus queries are untouched. The guard list covers the major Indian AMCs;
> add to it as needed if the corpus ever expands.

## Phase P5 — Generation + guardrails

| File | Role |
|------|------|
| `app/query/pii.py` | PAN/Aadhaar/email/phone/OTP/account scan + redaction, before logging or retrieval |
| `app/query/intent.py` | Advice/performance refusal gate; statement questions whitelisted as factual |
| `app/query/prompts.py` | Facts-only system prompt with the JSON output contract |
| `app/query/generator.py` | Groq call, retry, JSON parsing, context builder |
| `app/query/validator.py` | ≤3 sentences, no URL, no performance claim, known `block_id` |
| `app/logging_safe.py` | One JSON log line per stage; never receives raw question text |
| `app/routes/ask.py` | `POST /api/ask` orchestrator: PII → intent → retrieve → generate → validate → cite |

Pipeline stages are logged separately:

```json
{"request_id":"...","stage":"pii","pii_types":[]}
{"request_id":"...","stage":"intent","intent":"factual","matched":null}
{"request_id":"...","stage":"retrieve","n":5,"top":0.895}
{"request_id":"...","stage":"validate","ok":true,"reasons":[]}
```

Run the API:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

```powershell
curl -s -X POST http://localhost:8000/api/ask `
  -H "Content-Type: application/json" `
  -d '{\"question\":\"What is the exit load for HDFC Flexi Cap?\"}'
```

Live P5 matrix (requires a real `GROQ_API_KEY` in `.env`):

```powershell
.\.venv\Scripts\python.exe -m tests.manual_ask
```

### Phase P5 verification gate

- [x] `pytest -q` → **65 passed**.
- [x] PII refused before retrieval; a test asserts the PAN never appears in
      stage logs.
- [x] Advice and performance refused before retrieval; both cite the AMC page.
- [x] Unknown AMC (`SBI Bluechip`) refused as `out_of_corpus`.
- [x] All five factual PRD rows resolve to their expected source URL using the
      **real retriever** and a stubbed generator.
- [x] Validator enforces ≤3 sentences, no URL, no performance claim, and a
      retrieved `block_id`; one repair attempt is tested.
- [x] `qwen/qwen3.8-27b` confirmed live via `models.list()` and a JSON chat
      completion.
- [x] **Live 10-row matrix** → **9 passed, 0 failed, 1 known gap** (statement
      download). The five factual rows returned one sentence each and the
      expected source URL; advice, performance, PII, and out-of-corpus refusals
      all matched.
- [x] **Live latency ≤ 5000 ms** → max **1986 ms** (expense ratio); the other
      factual rows measured 384–1062 ms. Refusals short-circuit before Groq.

### Fixes applied to the phase spec

1. **Prompt braces.** `SYSTEM.format(context=...)` would have crashed on the
   JSON example (`{"answer": ...}`); the example is now written with doubled
   braces so only `{context}` is substituted.
2. **Intent order.** The spec checks advice before performance, which classifies
   “Which fund gave the best returns?” as `advice`; the P5 gate expects
   `performance`. Performance is checked first, with the statement whitelist
   still ahead of both.
3. **PII account pattern.** `\D{0,10}` missed “account number is 123…”; widened
   to `{0,20}`.
4. **Generation failures.** A missing key / provider error now returns a
   `generation_error` refusal instead of a 500.
5. **Validator breadth.** Plain “returns/performance/profit” are rejected, not
   just CAGR-style phrasing.
6. **Benchmark false positive.** The live gate rejected “NIFTY 500 Total Return
   Index” as a performance claim because the validator matched bare “Return”.
   The rule now allows “Return(s) Index/Tier” while still rejecting “gave 18%”,
   “returned 12%”, “12% returns”, CAGR, XIRR, and “outperformed”. Added
   regression tests.

### Known corpus gap — statement download

Still unresolved after P7: the PRD row “How do I download my capital-gains
statement?” has no source text in the five allowlisted pages. It currently
refuses as `out_of_corpus`. `tests/manual_ask.py` reports it as a known gap
rather than a failure. The remaining decision is to accept the refusal or add
one Groww statement-help URL to the allowlist.

## Phase P6 — Chat UI

Next.js 16 + React 19 + Tailwind 4 app in `frontend/`.

| File | Role |
|------|------|
| `lib/types.ts` | Shared `AskResponse` / `Message` types |
| `lib/apiClient.ts` | `POST /api/ask` client |
| `components/ChatShell.tsx` | Empty state, example chips, message state |
| `components/MessageList.tsx` | User bubbles, answer cards, thinking indicator |
| `components/AnswerCard.tsx` | Answer, one citation link, last-updated line, refusal tag |
| `components/ExampleChips.tsx` | The three PRD example questions |
| `components/Composer.tsx` | Bottom-pinned input; Enter sends, Shift+Enter newline |
| `next.config.ts` | `/api/:path*` → `http://localhost:8000/api/:path*` |

### Phase P6 verification gate

- [x] Empty state: welcome line, 3 PRD examples, and
      “Facts-only. No investment advice.”
- [x] Clicking an example submits and renders an answer card with a working
      Groww citation (`target="_blank"`, `rel="noopener noreferrer"`).
- [x] Composer stays pinned to the viewport bottom while the answer list
      scrolls (measured `composer.bottom == innerHeight`).
- [x] `Enter` sends; `Shift+Enter` inserts a newline without submitting.
- [x] Refusals render in the same card with the `facts-only` tag and a working
      citation (verified with the `out_of_corpus` response).
- [x] 375 px viewport: `document.scrollWidth == 375`, no horizontal scroll, and
      the composer remains pinned.
- [x] `npm run lint`, `npx tsc --noEmit`, and `npm run build` pass.

> **Live verification.** With a real `GROQ_API_KEY`, the UI was exercised in the
> in-app browser through the Next.js proxy against the running FastAPI backend:
> example 1 returned the Flexi Cap expense ratio (0.74%) and its Groww link,
> example 2 returned the ELSS 3-year lock-in and its link, and example 3
> returned the `out_of_corpus` refusal with the AMC link and `facts-only` tag.
> An advice question submitted through the composer also rendered the refusal
> card. No console errors were reported.

> **Known corpus gap in the UI.** The third PRD example (“How do I download my
> capital-gains statement?”) currently returns the `out_of_corpus` refusal
> because no allowlisted page contains statement instructions. The refusal card
> is the intended behaviour until the corpus decision is made.

## Phase P7 — Tests & QA

| File | Role |
|------|------|
| `backend/tests/test_pii.py` | PAN/Aadhaar/email/phone/OTP/account detection and redaction |
| `backend/tests/test_intent.py` | Advice, performance, and statement-as-factual classification |
| `backend/tests/test_validator.py` | Sentence cap, URL ban, performance claims, benchmark names |
| `backend/tests/test_retrieval.py` | Scheme detection, scores, external-AMC fail-closed |
| `backend/tests/test_ask_pipeline.py` | Full `/api/ask` flow with stubbed generation |
| `backend/tests/test_debug_route.py` | `/api/debug/retrieve` output, PII refusal, safe logs, 503 |
| `backend/app/routes/debug.py` | Raw P4 retrieval trace for the demo, no LLM call |
| `DEMO.md` | 3–5 minute demo script and PRD §14 matrix |

Run the suite:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Inspect retrieval without generation:

```powershell
curl.exe "http://localhost:8000/api/debug/retrieve?q=exit%20load%20HDFC%20Flexi%20Cap"
```

Expected: `scheme: "hdfc-flexi-cap"`, top chunk
`hdfc-flexi-cap::exit_load::0`, a score at or above `min_similarity`, and the
Groww Flexi Cap URL. The query is not written to the logs, and PII is rejected
with `400` before retrieval.

### Phase P7 verification gate

- [x] `pytest -q` → **71 passed**, covering PII, intent, validation, retrieval,
      the full `/api/ask` pipeline, and the debug route.
- [x] PRD §14 rows 1–5 and 7–10 are covered by automated tests and passed in the
      live 10-row matrix.
- [ ] PRD §14 row 6 (statement download) — **known corpus gap**: no allowlisted
      page contains statement instructions, so it returns the documented
      `out_of_corpus` refusal.
- [x] Demo script `DEMO.md` runs end-to-end in under 5 minutes, including the
      empty state, a factual answer, advice/PII/out-of-corpus refusals, and the
      retrieval trace.
- [x] README covers setup, architecture summary, phase gates, and the demo.
- [x] No raw question or PII appears in stage logs; tests assert the PAN is
      absent from both the response and captured log calls.
- [x] `npm.cmd run lint`, `npx tsc --noEmit`, and `npm.cmd run build` pass.

> **Final acceptance.** The implementation is complete for the five-page corpus.
> The only unmet PRD row is statement download. Closing it requires a product
> decision: accept the refusal or add one Groww statement-help URL to the
> allowlist. No other page has been crawled.

Do not crawl beyond the five URLs.
