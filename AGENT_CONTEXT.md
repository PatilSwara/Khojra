# Agent context

Updated: 2026-12-04 (Asia/Kolkata)

## User decisions
- Name: Khojra. Location: `C:\Projects\Khojra`.
- Build search, ranking and matching in stages; no chatbot.
- Package downloads are allowed. Jobs API calls remain disabled until the user authorizes live validation.
- Ask about material ambiguities rather than assuming. Tell the user when a JSearch key becomes necessary. Never request keys in chat; use secure local configuration.
- PostgreSQL is the database. Stage 2 uses its built-in full-text search. The bundled PostgreSQL has no pgvector extension; for Stage 4 the user chose PostgreSQL JSONB embeddings and exact cosine scoring over the small fixture corpus.
- The user chose the pinned, locally downloaded BGE small embedding model for Stage 4. Other model downloads remain unapproved.

## Stage status
Stages 1–4 are technically complete. The user authorized Stage 4 with "next" and "continue"; its evaluation labels remain provisional and unreviewed. Stop for review after Stage 4; do not begin Stage 5 without another instruction.

## Implemented
- Project-local PostgreSQL 17 via `embedded-postgres`, bound to `127.0.0.1:55432`, with separate application and test databases.
- Alembic migration for jobs, field constraints and GIN full-text index.
- Synthetic-only, idempotent importer with per-record error isolation; 14 fictional fixtures, 12 visible non-closed internships.
- FastAPI keyword search, explicit filters, pagination, facets, detail and health endpoints. Search never calls a provider.
- React/TypeScript/Vite search interface, details dialog and responsive layout. Keyword baseline remains separate from personalised matches.
- PostgreSQL tables for anonymous local demo users, persisted profiles and per-user saved jobs. Opaque HttpOnly cookie tokens are hashed in the database; state-changing routes guard browser origins. This is a local demo, not production authentication.
- Profile fields for skills, graduation year, country, role and location choices, work mode, maximum duration and minimum monthly INR stipend. Hard toggles require corresponding values.
- Three-valued eligibility for country, graduation year, hard preferences and listing status. Explicit conflicts are excluded; unknowns remain visible unless strict mode is selected. Remote does not prove a named city is supported.
- Deterministic rank components and field-backed reasons. Scores are relative ordering points, not hiring probabilities. Matching uses stored keyword hits and does not call a provider.
- Saved jobs persist across reloads for the same local cookie. Closed saved listings remain visible and labelled. Stale/unknown listings are labelled unverified.
- Stage 4 adds a pinned 384-dimensional quantized BGE model (`Qdrant/bge-small-en-v1.5-onnx-Q@aa8f8b060edb00e03bfdd08813a2949946c8ba55`), explicit download and changed-text rebuild commands. The local cache is ignored by Git. Startup and search never download a model.
- PostgreSQL `job_embeddings` table stores versioned vectors and text hashes. Eligibility precedes keyword, semantic and hybrid retrieval; each method retains up to 50 candidates. Exact cosine runs in Python over the small fixture corpus. Hybrid uses reciprocal rank fusion, constant 60. The original raw `/api/search` view remains separate.
- The UI switches retrieval methods under one profile and query, requires a nonblank query for semantic/hybrid, and explains scores within a method. A missing or stale embedding produces an explicit error rather than a keyword fallback.
- `eval/labels.json` has 18 provisional agent-drafted query judgments (11 development, 7 reserved). `eval/run.py` creates a fixed-corpus report, per-query results and quality/latency figures without jobs API calls.
- Python and npm dependencies installed and pinned. Setup script handles a changing bundled Python path; setup was run successfully on 2026-12-03.
- Python and frontend sources formatted; accidental frontend root-package link removed.
- Local Git repository with a checkpoint after each completed stage.
- Live-import flag is rejected; no JSearch integration or key exists.

## Verification
- Backend: 31 passing pytest checks against local PostgreSQL, including Stage 4 semantic retrieval without keyword overlap, hard eligibility, missing/stale embedding failure, hybrid fusion and changed-text-only rebuild. Tests mock inference and block external hosts.
- Browser: 6 passing Playwright checks with local mocked API responses and external hosts blocked. The Stage 4 check covers method switching, query requirement and model-unavailable errors.
- Real UI-to-API Stage 4 smoke passed: `backend APIs` returned 1 raw keyword card and 6 cards each on the first semantic/hybrid page; details and baseline switch worked. Zero external requests. Stage 3 profile/save/reload smoke also passed.
- Frontend production build passed; Stage 4 desktop/mobile screenshots and a real local screenshot inspected with no observed layout defect.
- Offline evaluation: 12/12 active internships indexed, 18 provisional queries, 0 constraint violations. Raw nDCG@10 on this fixture set: keyword 0.335, semantic 0.956, hybrid 0.956. Keyword returned no results for 10/18 full phrases. Profile ranking reduced query-only relevance, especially on reserved frontend/QA queries. Labels are not human-reviewed, so these are not live quality claims.
- Setup script completed; frontend and backend dependency installation succeeded without jobs API access.
- Re-import of all 14 fixtures returned `changed: 0` in Stage 2. A real Stage 4 embedding rebuild returned `embedded: 0, unchanged: 12` on a repeat run. No jobs API request or credit used through Stage 4.

## Environment and startup
- `README.md` has fresh setup and run instructions. `scripts/setup.ps1` installs packages and repairs `.venv` after Codex runtime updates.
- Local database must run in a separate terminal with `npm.cmd run db`. Then apply migrations/import, explicitly run `python -m backend.app.download_model` once and `python -m backend.app.rebuild_embeddings`, then run `npm.cmd run dev`. Restart the preview after backend code changes.
- `local_data/` and secrets are ignored by Git.

## Next stage
Stage 5: broader reliability and integration checks, ownership, Docker/CI and deploy preparation. Consider a pgvector-capable deployment database before a large live index. Review relevance labels with a human and enlarge the corpus before tuning or making retrieval-quality claims. Stop after the next authorized stage for review.

## Future dependency
The bundled PostgreSQL works through Stage 4 but does not include pgvector. Exact Python cosine over JSONB vectors is only suitable for the tiny fixture corpus. The 18 query judgments are agent-drafted and unreviewed. Job skills are unclassified mentions, source text spans are unavailable, and import time is not a posting date. A JSearch key is not needed for Stage 4. Source coverage remains unverified until an authorized, quota-bounded audit. No live jobs API calls have been made.

## Resume protocol
Read this file and `AGENTS.md`, inspect the actual code, run relevant checks, work only on the next authorized stage, and update implementation, test results, blockers and next steps before stopping. Do not turn fixture results into live product claims.
