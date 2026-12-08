# Khojra

Khojra is an internship search and matching project for CS students in India. **Stages 1–6 are complete.** The app has keyword, semantic and hybrid retrieval, transparent profile ranking, and a reproducible fixture evaluation. The local database holds 14 fictional fixtures and 65 unverified source listings from nine user-run JSearch calls. One original page lost its snapshot; eight later pages are ledger-verified. No India-wide coverage or application success is claimed. See the [Stage 6 source audit](docs/LIVE_AUDIT.md).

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
- A separate, disabled-by-default JSearch audit command with a PostgreSQL credit ledger, one-page requests, private sanitized snapshots, offline replay, source metadata and an audit report generator. The eight-query audit is complete with nine charged calls, including one recapture after a lost snapshot.

Use **Matches for you** to search and switch between keyword, semantic and hybrid retrieval under one saved profile. Enter a query to enable semantic or hybrid. **Raw keyword baseline** keeps the original search and filters without profile ranking.

## Local setup (Windows PowerShell)

Requires Node.js 20+ and Python 3.12. Run these commands from `C:\Projects\Khojra`.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The setup script creates or repairs `.venv`, installs the pinned Python packages and installs both Node package sets. It does not call any jobs API. Stop the preview and database before rerunning setup so npm can replace its files. If automatic Python discovery fails, use `-PythonPath 'C:\path\to\python.exe'`. New local databases use UTF-8. The original Windows-1252 databases were copied non-destructively into UTF-8 databases with `python -m scripts.migrate_utf8`; the original databases remain as a backup.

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

The explicit model command contacts Hugging Face to fetch the pinned quantized model; it does not call a jobs API. Normal startup, search, tests, evaluation and rebuild use the local cache only. The database and model live under ignored `local_data/`. The audit command reads process environment by default; only the user-run `--execute --use-env-file` command reads `.env`. The local PostgreSQL package is `embedded-postgres`; no system-wide database or Docker installation is needed. Python environments created from Codex's bundled runtime may need repair after an app update; rerun `setup.ps1` if `.venv` stops launching. Profile and saved-job access use an anonymous cookie in this browser, not production authentication. Use **Reset local demo data** in the profile to delete your current profile and saves. Clearing the cookie directly loses access to that data; expired records are removed on a later session start.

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

The backend tests use a separate local PostgreSQL database and mock embeddings and provider responses. The default browser tests mock the local API and block external hosts; the opt-in test connects to the real local API and also blocks external hosts. Evaluation uses fixed fixtures and the cached model. The cleanup command deletes expired local demo sessions and their profiles/saves; it does not contact a provider. Normal search, startup, tests and migrations never call a jobs provider. Only the explicit JSearch audit command with `--execute`, a process key and an enabled flag can make a provider request; the backend rejects the old live-import flag. The user runs the key-bearing command in a terminal they control.

## Stage 6 source audit

The direct [JSearch API](https://www.openwebninja.com/api/jsearch) is the proposed source. Its [documentation](https://github.com/OpenWeb-Ninja/openwebninja-skills/blob/main/openwebninja/apis/jsearch/README.md) describes one credit for a one-page search. The project plans eight India internship queries (at most 8 initial credits), caps the audit at 10 reserved credits and total development at 20. A failed or uncertain request stays charged in the local ledger; there is no automatic retry. Check your account's actual balance and terms before enabling calls.

With PostgreSQL running, inspect the zero-call plan:

```powershell
.\.venv\Scripts\python.exe -m backend.app.live_audit --limit 8
```

If you prefer a file, create `C:\Projects\Khojra\.env` directly beside this README. Put these lines in it, replacing the placeholder with your key. `.env` is ignored by Git. The agent may check that the file exists but must never read its contents or run the key-bearing command.

```text
JSEARCH_API_KEY=your_actual_key
KHOJRA_ALLOW_JSEARCH_AUDIT=true
KHOJRA_DEVELOPMENT_CREDIT_CAP=20
```

With PostgreSQL running, **you** run the first one-page check in your terminal:

```powershell
.\.venv\Scripts\python.exe -m backend.app.live_audit --execute --use-env-file --limit 1
```

Without `--execute --use-env-file`, the audit command does not read `.env`. If you prefer not to keep a key file, use the terminal-only option below instead. The key is prompted without displaying it and removed from that terminal's environment when the command finishes:

```powershell
$secret = Read-Host 'JSearch API key' -AsSecureString
$env:JSEARCH_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
$env:KHOJRA_ALLOW_JSEARCH_AUDIT = 'true'
try {
  .\.venv\Scripts\python.exe -m backend.app.live_audit --execute --limit 1
} finally {
  Remove-Item Env:JSEARCH_API_KEY -ErrorAction SilentlyContinue
  Remove-Item Env:KHOJRA_ALLOW_JSEARCH_AUDIT -ErrorAction SilentlyContinue
  $secret.Dispose()
}
```

On a fresh database, continue in small batches with `--limit 3`, `--limit 6` and `--limit 8`, inspecting each batch before spending more credits. The command skips plan keys already reserved in the ledger. On this database, all eight current plan keys are captured, so the default dry-run reports zero provider calls. The agent can run the commands below without the key:

```powershell
.\.venv\Scripts\python.exe -m backend.app.live_report
.\.venv\Scripts\python.exe -m backend.app.rebuild_embeddings
```

The follow-up audit skips any already reserved page. Snapshots and the measured report stay under ignored `local_data/jsearch/`. Inspect the report's private review links manually: a syntactically valid application URL is not proof that a listing is active or suitable for Indian students. Stored records keep unknown eligibility and status unknown; absence from a partial response never closes an older listing. Search and browsing use only PostgreSQL. A new import needs the explicit embedding rebuild before semantic or hybrid matching works over those jobs. The current exact personalized scan stops above 1,000 active internships.

One initial live page used a credit and imported 10 jobs after the UTF-8 correction. An offline test later overwrote its saved snapshot; the test data was removed from the application database and the fake file was quarantined. Tests now use isolated paths, and snapshot files cannot be overwritten by the capture code. The user recaptured the first query under a new plan key and completed seven other fixed queries. The eight verified pages returned 65 rows and 61 unique mechanically importable candidates; the database contains those 61 plus four unverified listings preserved only from the lost first page. The lost page remains charged and excluded from snapshot-backed metrics. All 61 verified candidates lacked structured pay and skill arrays; seven had a city in the title that disagreed with the source city and now import with unknown location. The remote query returned ten rows, but none had a true remote flag or an explicit India country field. The private report and figure are under `local_data/jsearch/`; the public [audit summary](docs/LIVE_AUDIT.md) explains the measured limits. Nine of the ten-credit audit cap were used.

## Current limits

- The application database mixes fictional examples and 65 unverified source listings from nine charged calls, eight with verified saved pages. This sample does not establish India internship coverage, listing freshness or application success.
- The 0–100 points are weighted ordering signals: chosen retrieval method 30, listed skills 25, role 15, location 10, work mode 10, duration 5 and stipend 5. Blank preferences and unstated fields add no positive points. Skill mentions are not classified as required skills.
- The bundled PostgreSQL lacks pgvector. By the user's choice, 384-value embeddings are stored in PostgreSQL JSONB and exact cosine scores are computed in Python over the small fixture corpus. Personalized retrieval rejects indexes over 1,000 active internships before loading them; each method retains up to 50 candidates after eligibility filtering. A large live index needs database vector search and bounded retrieval.
- The 18 relevance judgments are agent-drafted and unreviewed. On these fixtures semantic and hybrid retrieved more query-relevant jobs than the fixed keyword search, but hybrid did not improve on semantic alone. The fixed profile sometimes pushed query-relevant jobs down. See the measured report; these are not live-search quality claims.
- The fictional fixtures have no source posting date. Live imports can store a provider posting date separately from observation time, but neither verifies that an application is still open.
- The anonymous cookie is only a local demo identity. Production use needs real authentication and stronger privacy controls. The local reset and expiry cleanup are demo controls, not production account management.
- No real freshness, API coverage, user adoption or search-quality claims can be made from these fixtures.
- Stored source listings are labelled unverified. The source review found a likely stale internship period, a passed application deadline, contradictory work-mode text, estimated pay on aggregators and title/source city conflicts. Work mode, pay and eligibility from JSearch need better evidence before precise live filtering is reliable.

Read [AGENT_CONTEXT.md](AGENT_CONTEXT.md) before continuing and [docs/STAGES.md](docs/STAGES.md) for stage boundaries.
