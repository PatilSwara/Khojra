# Khojra

Khojra is an internship search and matching project for CS students in India. **Stage 3 is complete:** a local, PostgreSQL-backed keyword baseline and transparent personalised matching demo. All 14 records are fictional fixtures; 12 appear in internship search, while a closed listing and a training advertisement are excluded. No live jobs source has been connected or queried.

## What works now

- PostgreSQL full-text search over titles, skills and descriptions, with a GIN index and relevance ordering.
- Explicit location, role, work-mode, maximum-duration and minimum-monthly-stipend filters.
- Optional inclusion of listings whose duration or stipend is unknown. Unknown details remain labelled as such.
- A profile saved in PostgreSQL for an anonymous local browser session, with skills, graduation year and preferences.
- Eligibility checks for country and graduation year, plus optional hard requirements for location, work mode, duration and monthly stipend. Explicit conflicts are excluded. Missing evidence is labelled unknown and can be hidden with strict mode.
- Deterministic ranking of eligible listings using keyword relevance and profile fit. Job details show field-backed reasons and score components. Scores order this local result set; they are not hiring probabilities.
- Saved jobs that persist across reloads in the same browser session. Closed saved listings remain visible and labelled.
- Paginated results, job details, mobile layout, loading and empty states.
- An explicit, repeatable synthetic-data import. It updates changed records and skips unchanged ones.

Use **Matches for you** for profile-based ordering or **Keyword baseline** for the original search and filters. Semantic search and its measured comparison with the keyword baseline are Stage 4.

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

The database and credentials live under `local_data/`, which is ignored by Git. The local PostgreSQL package is `embedded-postgres`; no system-wide database or Docker installation is needed for this stage. Python environments created from Codex's bundled runtime may need repair after an app update; rerun `setup.ps1` if `.venv` stops launching. Profile and saved-job access use an anonymous cookie in this browser, not production authentication. Clearing it loses access to that profile and its saves.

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
- The 0–100 ranking points are weighted, relative ordering signals: keyword 30, listed skills 25, role 15, location 10, work mode 10, duration 5 and stipend 5. Blank preferences and unstated listing fields contribute no positive points. Job skill mentions are not classified as required skills.
- Matching ranks all stored keyword hits in memory, which is suitable for the tiny fixture corpus. Bounded retrieval and pagination before ranking are needed for a large live index.
- A source's posting date and verified freshness are not available in these fixtures. Import date is not treated as posting date.
- The anonymous cookie is only a local demo identity. Production use needs real authentication, session cleanup and privacy controls.
- No real freshness, API coverage, user adoption or search-quality claims can be made from these fixtures.
- Stale or unverified listings are labelled. Confirm pgvector support and an offline embedding model before Stage 4. A JSearch key is not needed until an explicitly authorized live-source audit.

Read [AGENT_CONTEXT.md](AGENT_CONTEXT.md) before continuing and [docs/STAGES.md](docs/STAGES.md) for stage boundaries.
