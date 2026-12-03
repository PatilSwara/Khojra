# Khojra

Khojra is an internship search and matching project for CS students in India. **Stage 2 is complete:** a local, PostgreSQL-backed keyword-search baseline with a browser interface. The current 14 records are fictional fixtures; 12 are visible in internship search, while a closed listing and a training advertisement are excluded. No live job source has been connected or queried.

## What works now

- PostgreSQL full-text search over titles, skills and descriptions, with a GIN index and relevance ordering.
- Explicit location, role, work-mode, maximum-duration and minimum-monthly-stipend filters.
- Optional inclusion of listings whose duration or stipend is unknown. Unknown details remain labelled as such.
- Paginated results, job details, mobile layout and a browser-local profile draft.
- An explicit, repeatable synthetic-data import. It updates changed records and skips unchanged ones.

The profile draft **does not change results yet**. Eligibility matching, personalised ranking and saved jobs are Stage 3. Semantic search and the comparison with keyword search are Stage 4.

## Local setup (Windows PowerShell)

Requires Node.js 20+ and Python 3.12. Run these commands from `C:\Projects\Khojra`.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The setup script creates or repairs `.venv`, installs the pinned Python packages and installs both Node package sets. It does not call any jobs API. If automatic Python discovery fails, use `-PythonPath 'C:\path\to\python.exe'`.

Keep the database running in its own terminal:

```powershell
npm.cmd run db
```

In a second terminal, create the schema and import fictional records. The import is safe to repeat:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.app.import_fixtures data\synthetic_jobs.json
```

In a third terminal, start the local preview:

```powershell
npm.cmd run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The API runs at `http://127.0.0.1:8000/api/health`. Both bind to this computer. Stop the preview and database with Ctrl+C in their respective terminals.

The database and credentials live under `local_data/`, which is ignored by Git. The local PostgreSQL package is `embedded-postgres`; no system-wide database or Docker installation is needed for this stage. Python environments created from Codex's bundled runtime may need repair after an app update; rerun `setup.ps1` if `.venv` stops launching.

## Checks

With the database terminal running:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build
```

With the preview also running:

```powershell
cd frontend
npx.cmd --no-install playwright test
```

The backend tests use a separate local PostgreSQL database. Browser tests block requests to external hosts. Normal search, startup, tests and migrations never call a jobs provider. A live import command does not exist yet, and the backend rejects the live-import flag.

## Current limits

- All opportunities are fictional and cannot be applied to.
- The profile draft stays in this browser and is not used by search.
- The duration/stipend filters only enforce their own fields; full eligibility is a later stage.
- No real freshness, API coverage, user adoption or search-quality claims can be made from these fixtures.
- Stale-listing display and pgvector support must be checked before live jobs and semantic search.

Read [AGENT_CONTEXT.md](AGENT_CONTEXT.md) before continuing and [docs/STAGES.md](docs/STAGES.md) for stage boundaries.
