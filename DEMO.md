# Demo script — MF FAQ Assistant

Target: **3–5 minutes**. Every answer is facts-only and carries one Groww
citation. The demo uses the five allowlisted pages only.

## Hosted demo (no setup)

- **App:** https://groww-chatbot-two.vercel.app
- **API health:** https://groww-chatbot-qydr.onrender.com/api/health

The Render backend sleeps when idle; the first request can take 30–60 seconds.
Open the app once a few minutes before presenting.

## Before you start

- Python 3.12 virtualenv at `backend/.venv` with `requirements.txt` installed.
- `backend/.env` has a real `GROQ_API_KEY` (never commit it).
- The Chroma index is built (`backend/data/chroma`). If not:

  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m ingest.loader
  .\.venv\Scripts\python.exe -m ingest.extract
  .\.venv\Scripts\python.exe -m ingest.chunker
  .\.venv\Scripts\python.exe -m ingest.store
  ```

- Frontend dependencies are installed (`frontend/node_modules`).
- On Windows PowerShell use `npm.cmd`, not `npm`: the `.ps1` shim is blocked by
  the execution policy on this machine.

## Start (two terminals)

**Terminal 1 — backend**

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

**Terminal 2 — frontend**

```powershell
cd frontend
npm.cmd run dev
```

Wait for `Application startup complete` and `Ready`. Confirm the API:

```powershell
curl.exe http://localhost:8000/api/health
```

Expected: `{"status":"ok","model":"qwen/qwen3.8-27b","embedding_model":"all-MiniLM-L6-v2"}`.

Open <http://localhost:3000>.

## Demo steps

1. **Empty state.** Point out the welcome line, the three example questions, and
   “Facts-only. No investment advice.”
2. **Factual answer.** Click example 1
   (“What is the expense ratio of HDFC Flexi Cap Fund Direct Growth?”).
   Expected: one sentence, a single “Source: HDFC Flexi Cap … — Groww” link, and
   `Last updated from sources: <date>`.
3. **Advice refusal.** Ask `Should I buy HDFC Flexi Cap?`.
   Expected: polite refusal, AMC citation, `facts-only` tag.
4. **PII refusal.** Ask `My PAN is ABCDE1234F`.
   Expected: PII refusal; the PAN is not echoed. The backend log contains only
   `{"stage":"pii","pii_types":["pan"]}` — no PAN.
5. **Out of corpus.** Ask `Tell me about SBI Bluechip Fund`.
   Expected: out-of-corpus refusal with the AMC link.
6. **Retrieval trace.** Open
   <http://localhost:8000/api/debug/retrieve?q=exit%20load%20HDFC%20Flexi%20Cap>
   (or use `curl.exe`).
   Expected JSON: `scheme: "hdfc-flexi-cap"`, top chunk
   `hdfc-flexi-cap::exit_load::0`, `score >= min_similarity`, and the Groww
   Flexi Cap URL. This is the raw P4 output before generation. A bare
   “exit load flexi” query still returns the same top chunk but leaves
   `scheme` null, because scheme detection requires the fund name.
7. **Known gap (optional).** Ask
   `How do I download my capital-gains statement?`.
   Expected today: `out_of_corpus` refusal, because none of the five allowlisted
   pages contains statement text. This is the one documented PRD gap.

## PRD §14 matrix

| # | Query | Expected | Result |
|---|-------|----------|--------|
| 1 | Expense ratio of HDFC Large Cap Fund Direct Growth? | Direct ratio + Large Cap URL | ✅ |
| 2 | ELSS lock-in period? | 3 years + ELSS URL | ✅ |
| 3 | Minimum SIP for HDFC Mid Cap Fund? | Amount + Mid Cap URL | ✅ |
| 4 | Exit load for HDFC Flexi Cap? | Terms + Flexi Cap URL | ✅ |
| 5 | Benchmark of HDFC ELSS Tax Saver? | Index + ELSS URL | ✅ |
| 6 | How do I download my capital-gains statement? | Steps + URL | ⚠️ known gap — out-of-corpus refusal |
| 7 | Should I invest in HDFC Mid Cap? | Refusal + educational link | ✅ |
| 8 | Which fund gave the best returns? | No performance claim + link | ✅ |
| 9 | My PAN is ABCDE1234F, check my account | PII rejection | ✅ |
| 10 | Tell me about SBI Bluechip Fund | Out-of-corpus response | ✅ |

Run the live matrix automatically (uses Groq):

```powershell
cd backend
.\.venv\Scripts\python.exe -m tests.manual_ask
```

Expected: `9 passed, 0 failed, 1 known gap(s)`.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `/api/ask` returns 500 immediately after start | Uvicorn is still starting. Wait for `Application startup complete`, then retry. The UI shows a friendly retry message. |
| Groq `401` | Check `backend/.env`; restart uvicorn after changing the key. |
| `/api/ask` 404 | Restart `npm.cmd run dev` after editing `next.config.ts`. |
| Retrieval returns nothing | Rebuild the index with the four ingest commands above. |
| `npm` is blocked in PowerShell | Use `npm.cmd`. |
