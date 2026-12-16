# Khojra

Khojra is a local internship search and matching prototype for computer science students in India. It searches jobs stored in PostgreSQL and ranks matches against a saved profile. The stack is FastAPI, React/TypeScript and PostgreSQL; the interface is form-based, with no chatbot.

## What it does

- Searches titles, descriptions and skills with PostgreSQL full-text search. Semantic search uses a pinned, locally cached BGE-small embedding model; hybrid search combines keyword and semantic ranks with reciprocal rank fusion.
- Checks stated eligibility and profile requirements before ranking. Explicit conflicts are excluded; missing country, stipend, duration or work-mode evidence stays **unknown** and can be hidden with strict mode.
- Shows field-backed score components and reasons. Scores order results within a retrieval method; they are not hiring probabilities.
- Lets a local browser session save a profile and jobs, inspect listing details and reset its demo data.
- Imports fictional fixtures for offline use. A separate, explicit JSearch audit path can capture and replay source pages, with a PostgreSQL credit ledger and no automatic retry. Search and browsing never call the jobs provider.

## Data and evidence

A fresh checkout contains **14 fictional fixtures**, including 12 active internships. They are examples, not real openings. JSearch responses and imported source listings are not distributed with the repository. Imported listings are labelled unverified because a provider result does not establish that an application is still open or that every eligibility field is correct.

The [offline retrieval comparison](eval/report.md) uses 18 provisional, agent-drafted judgments over fictional jobs. Its quality and latency figures are regression evidence for that small corpus, not a measure of live search quality. The separate [JSearch source audit](docs/LIVE_AUDIT.md) reports a bounded first-page sample and its missing-field limits. It is not evidence of India-wide coverage or real-user adoption.

## Run locally on Windows

Requires Python 3.12 and Node.js 20+. In PowerShell, run from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Start the bundled PostgreSQL server in one terminal:

```powershell
npm.cmd run db
```

In a second terminal, apply migrations and load the fictional fixtures:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.app.import_fixtures data\synthetic_jobs.json
```

Keyword search works at this point. To enable semantic and hybrid search, explicitly download the pinned model once and build embeddings:

```powershell
.\.venv\Scripts\python.exe -m backend.app.download_model
.\.venv\Scripts\python.exe -m backend.app.rebuild_embeddings
```

The model download contacts Hugging Face; normal startup, search and embedding rebuild use the local cache. Model files and database files stay under ignored `local_data/`.

Start the API and frontend in a third terminal:

```powershell
npm.cmd run dev
```

Open <http://127.0.0.1:5173>. Use **Raw keyword baseline** for unpersonalized search or **Matches for you** to compare retrieval methods under a saved profile. Semantic and hybrid matching require a nonblank query and current embeddings. An [optional Docker Compose setup](docs/CI.md) runs the fictional-data app without a jobs API key.

## Checks

With the local database running, backend tests use a separate test database and mocked provider responses:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build
```

The frontend browser suite uses mocked API responses and Microsoft Edge on Windows. From `frontend/`, run:

```powershell
npx.cmd --no-install playwright test
```

To regenerate the fictional-corpus evaluation after building embeddings, run `.\.venv\Scripts\python.exe -m eval.run` from the repository root. GitHub Actions also runs backend, frontend and container smoke checks; see [CI details](docs/CI.md).

### Compare a partial-keyword fallback

After local setup, fixture import and embedding rebuild, activate the project Python environment and run this command from the repository root:

```sh
python -m eval.compare local_data/development-results.json
```

Use a fresh output filename for each run. This read-only experiment compares the app’s keyword, semantic and hybrid modes with an evaluation-only variant. When an ordinary multi-term keyword search returns zero hits, the variant retries with OR between the terms.

| Method | Empty searches (out of 11) | Raw nDCG@10 |
|---|---:|---:|
| Keyword | 7 | 0.282 |
| Keyword with fallback | 0 | 0.860 |
| Semantic | 0 | 0.941 |
| Hybrid | 0 | 0.941 |

These results use 11 agent-judged development queries over 12 active fictional internships, with 10 eligible or unknown for the fixed profile. Raw nDCG@10 measures the order of the first ten results before profile re-ranking.

For a fresh evaluation, copy the [blank grading workbook](eval/grading-template.xlsx) into `local_data/` as `ratings.xlsx`. Enter queries before opening the shuffled listings, then grade every listing for each used query. Use aliases for the author and grader. Install the optional spreadsheet reader and run:

```sh
python -m pip install openpyxl
python -m eval.import_workbook local_data/ratings.xlsx local_data/grades.json
python -m eval.compare local_data/human-results.json --human local_data/grades.json
```

## Current limits

- This is a local demo with anonymous browser sessions, not production authentication or deployment.
- Embeddings are stored in PostgreSQL JSONB and scored with exact cosine in Python. Personalized retrieval rejects indexes above 1,000 active internships; larger indexes need bounded, indexed vector search.
- Provider listings often omit structured pay, skills, work mode and eligibility. Unknown values are not filled from guesses, and imported listings need source verification before applying.
- The fixture evaluation has no human-reviewed relevance labels or real-user outcomes.
