# Khojra

Khojra is an internship search and matching project for CS students in India. **Stage 5 is complete:** offline keyword, semantic and hybrid retrieval, transparent profile ranking, a reproducible fixture evaluation, and local reliability checks. All 14 records are fictional; 12 appear in internship search. No live jobs source has been connected or queried.

## What works now

- PostgreSQL full-text search over titles, skills and descriptions, with a GIN index and relevance ordering.
- Explicit location, role, work-mode, maximum-duration and minimum-monthly-stipend filters.
- Optional inclusion of listings whose duration or stipend is unknown. Unknown details remain labelled as such.
- A profile saved in PostgreSQL for an anonymous local browser session, with skills, graduation year and preferences.
- Eligibility checks for country and graduation year, plus optional hard requirements for location, work mode, duration and monthly stipend. Explicit conflicts are excluded. Missing evidence is labelled unknown and can be hidden with strict mode.
- Keyword, semantic and hybrid retrieval over the same eligible stored listings. The local BGE small model embeds job text and search queries; hybrid combines keyword and semantic ranks with reciprocal rank fusion. The existing raw keyword view remains separate.
- Deterministic profile ranking after retrieval. Job details show field-backed reasons and score components. Scores order results within one method; they are neither hiring probabilities nor comparable across methods.
- Versioned 384-dimensional embeddings stored in PostgreSQL. An explicit rebuild updates only listings whose searchable text changed. Search and startup only load the cached model locally.
- An offline evaluation with 18 provisional query judgments, a development/reserved split, retrieval and profile ablation, latency measurements and figures in [eval/report.md](eval/report.md).
- Saved jobs that persist across reloads in the same browser session. Closed saved listings remain visible and labelled.
- A two-step reset control deletes the current local profile and saved jobs, then starts a fresh anonymous session. Expired local sessions are removed when a browser starts a session; an explicit cleanup command is also available.
- Paginated results, job details, mobile layout, loading and empty states.
- An explicit, repeatable synthetic-data import. It updates changed records and skips unchanged ones.

Use **Matches for you** to search and switch between keyword, semantic and hybrid retrieval under one saved profile. Enter a query to enable semantic or hybrid. **Raw keyword baseline** keeps the original search and filters without profile ranking.

## Local setup (Windows PowerShell)

Requires Node.js 20+ and Python 3.12. Run these commands from `C:\Projects\Khojra`.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The setup script creates or repairs `.venv`, installs the pinned Python packages and installs both Node package sets. It does not call any jobs API. Stop the preview and database before rerunning setup so npm can replace its files. If automatic Python discovery fails, use `-PythonPath 'C:\path\to\python.exe'`.

Keep the database running in its own terminal:

```powershell
npm.cmd run db
```

In a second terminal, create the schema and import fictional records. The import is safe to repeat. Download the pinned BGE model explicitly once, then build the local embedding index:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.app.import_fixtures data\synthetic_jobs.json
.\.venv\Scripts\python.exe -m backend.app.download_model
.\.venv\Scripts\python.exe -m backend.app.rebuild_embeddings
```

In a third terminal, start the local preview:

```powershell
npm.cmd run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The API runs at `http://127.0.0.1:8000/api/health`. Both bind to this computer. Stop the preview and database with Ctrl+C in their respective terminals.

The explicit model command contacts Hugging Face to fetch the pinned quantized model; it does not call a jobs API. Normal startup, search, tests, evaluation and rebuild use the local cache only. The database, model and credentials live under ignored `local_data/`. The local PostgreSQL package is `embedded-postgres`; no system-wide database or Docker installation is needed. Python environments created from Codex's bundled runtime may need repair after an app update; rerun `setup.ps1` if `.venv` stops launching. Profile and saved-job access use an anonymous cookie in this browser, not production authentication. Use **Reset local demo data** in the profile to delete your current profile and saves. Clearing the cookie directly loses access to that data; expired records are removed on a later session start.

An optional Docker Compose path and its checks are documented in [docs/CI.md](docs/CI.md). It serves the same fictional-data app and needs no jobs API key.

## Checks

With the database terminal running:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build
.\.venv\Scripts\python.exe -m eval.run
.\.venv\Scripts\python.exe -m backend.app.prune_sessions
```

With the preview also running:

```powershell
cd frontend
npx.cmd --no-install playwright test
```

To test real browser-to-API ownership with the database, imported fixtures and preview running:

```powershell
$env:KHOJRA_REAL_E2E = '1'
npx.cmd --no-install playwright test e2e/local.integration.spec.ts
Remove-Item Env:KHOJRA_REAL_E2E
```

The backend tests use a separate local PostgreSQL database and mock embeddings. The default browser tests mock the local API and block external hosts; the opt-in test connects to the real local API and also blocks external hosts. Evaluation uses fixed fixtures and the cached model. The cleanup command deletes expired local demo sessions and their profiles/saves; it does not contact a provider. Normal search, startup, tests and migrations never call a jobs provider. A live import command does not exist yet, and the backend rejects the live-import flag.

## Current limits

- All opportunities are fictional and cannot be applied to.
- The 0–100 points are weighted ordering signals: chosen retrieval method 30, listed skills 25, role 15, location 10, work mode 10, duration 5 and stipend 5. Blank preferences and unstated fields add no positive points. Skill mentions are not classified as required skills.
- The bundled PostgreSQL lacks pgvector. By the user's choice, 384-value embeddings are stored in PostgreSQL JSONB and exact cosine scores are computed in Python over the small fixture corpus. Personalized retrieval rejects indexes over 1,000 active internships before loading them; each method retains up to 50 candidates after eligibility filtering. A large live index needs database vector search and bounded retrieval.
- The 18 relevance judgments are agent-drafted and unreviewed. On these fixtures semantic and hybrid retrieved more query-relevant jobs than the fixed keyword search, but hybrid did not improve on semantic alone. The fixed profile sometimes pushed query-relevant jobs down. See the measured report; these are not live-search quality claims.
- A source's posting date and verified freshness are not available in these fixtures. Import date is not treated as posting date.
- The anonymous cookie is only a local demo identity. Production use needs real authentication and stronger privacy controls. The local reset and expiry cleanup are demo controls, not production account management.
- No real freshness, API coverage, user adoption or search-quality claims can be made from these fixtures.
- Stale or unverified listings are labelled. A JSearch key is not needed until an explicitly authorized live-source audit.

Read [AGENT_CONTEXT.md](AGENT_CONTEXT.md) before continuing and [docs/STAGES.md](docs/STAGES.md) for stage boundaries.
