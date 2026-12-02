# MF FAQ Assistant — facts-only RAG demo

A facts-only FAQ assistant for **HDFC Mutual Fund** schemes, grounded in five
official Groww pages. Every answer carries one source link. No investment advice.

- Product requirements: [`../prd.md`](../prd.md)
- Design: [`../architecture.md`](../architecture.md)
- Build plan: [`../implementation.md`](../implementation.md)

## Status

**Phase P0 (project skeleton) — implemented.**

| Phase | Scope | Status |
|-------|-------|--------|
| P0 | Skeleton, config, health endpoint | ✅ done |
| P1 | Loading (fetch + extract 5 URLs) | ⬜ next |
| P2 | Chunking | ⬜ |
| P3 | Embedding + ChromaDB | ⬜ |
| P4 | Retrieval + citation | ⬜ |
| P5 | Generation + guardrails | ⬜ |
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

## Next: P1 — Loading

1. Create `backend/ingest/registry.py` with the frozen 5-URL allowlist.
2. Create `loader.py` (robots check, redirect guard, raw cache) and
   `extract.py` (main-content extraction).
3. Run `python -m ingest.loader` then `python -m ingest.extract`.
4. Gate: every scheme page yields ≥ 8 clean blocks containing real facts.

Do not crawl beyond the five URLs.
