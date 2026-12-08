# Agent context

Updated: 2026-12-08 (Asia/Kolkata)

## User decisions
- Name: Khojra. Location: `C:\Projects\Khojra`.
- Build search, ranking and matching in stages; no chatbot.
- Package downloads are allowed. Jobs API calls remain disabled until the user authorizes live validation.
- Ask about material ambiguities rather than assuming. Tell the user when a JSearch key becomes necessary. Never request keys in chat; use secure local configuration.
- PostgreSQL is the database. Stage 2 uses its built-in full-text search. The bundled PostgreSQL has no pgvector extension; for Stage 4 the user chose PostgreSQL JSONB embeddings and exact cosine scoring over the small fixture corpus.
- The user chose the pinned, locally downloaded BGE small embedding model for Stage 4. Other model downloads remain unapproved.

## Stage status
Stages 1–5 are technically complete. The user authorized Stage 5 with "continue" and made `C:\Projects\Khojra` a writable workspace root. Stage 4 evaluation labels remain provisional and unreviewed. Stop for review after Stage 5; do not begin Stage 6 without another instruction.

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
- Stage 5 adds an owner-scoped `DELETE /api/session` and two-step UI reset. It deletes that anonymous user's profile and saves, clears the cookie, and starts a fresh local demo. Expired sessions are pruned on session start or by `python -m backend.app.prune_sessions`; profile/saves cascade with the session. The UI recovers from 401s on search, saved lists, profile writes and save actions by starting a fresh session and explaining the reset.
- Exact personalized retrieval counts active internships before loading and rejects indexes above 1,000 with an explicit 503. Raw keyword search remains available; a large live index still needs indexed vector retrieval.
- Optional Docker Compose configuration uses PostgreSQL 17, a one-shot migration/fictional import, an API container and a same-origin web proxy bound to loopback. It makes no jobs API or model download calls. A local pinned model cache can be mounted and embeddings rebuilt explicitly inside the backend container.
- GitHub Actions configuration checks backend, mocked browser and a container smoke flow. The smoke checks health, profile edit, keyword match, save and reset through the web proxy. There is no configured Git remote, and Docker is unavailable on this machine, so the workflow and container startup have not run.
- Python and npm dependencies installed and pinned. Setup script handles a changing bundled Python path; setup was run successfully on 2026-12-03.
- Stage 5 fixed setup's stale-venv probe after a Codex runtime change. On 2026-12-08 the Python environment was rebuilt against the current Python 3.12 runtime and both pinned npm package sets were reinstalled. Stop database/preview before rerunning setup because npm replaces the embedded PostgreSQL package files.
- Python and frontend sources formatted; accidental frontend root-package link removed.
- Local Git repository with a checkpoint after each completed stage.
- Live-import flag is rejected; no JSearch integration or key exists.

## Verification
- Backend: 35 passing pytest checks against the separate local PostgreSQL test database on 2026-12-08. These cover Stage 4 retrieval plus Stage 5 session ownership, reset, expiry cleanup and the 1,000-row exact-scan guard. Tests mock inference and block external hosts. The managed environment required `-p no:cacheprovider --basetemp=local_data/pytest-tmp` because its default Windows temp folder was inaccessible.
- Browser: 13 passing mocked Playwright checks on 2026-12-08, with external hosts blocked. They cover profile/search/save/reload, failure recovery, reset and expired-session recovery. One opt-in real browser-to-local-API ownership test also passed with two isolated browser contexts. No jobs API was called.
- Real UI-to-API Stage 4 smoke passed: `backend APIs` returned 1 raw keyword card and 6 cards each on the first semantic/hybrid page; details and baseline switch worked. Zero external requests. Stage 3 profile/save/reload smoke also passed.
- Frontend production build, Prettier check, Black check and `node --check scripts/dev.mjs` passed on 2026-12-08. Stage 4 desktop/mobile screenshots and a real local screenshot were inspected earlier with no observed layout defect.
- Offline evaluation: 12/12 active internships indexed, 18 provisional queries, 0 constraint violations. Raw nDCG@10 on this fixture set: keyword 0.335, semantic 0.956, hybrid 0.956. Keyword returned no results for 10/18 full phrases. Profile ranking reduced query-only relevance, especially on reserved frontend/QA queries. Labels are not human-reviewed, so these are not live quality claims.
- A Stage 5 local API integration script passed on 2026-12-04: health, profile update, keyword matches, saved job, session reset and fresh empty state. The same script is in the CI container smoke check, but its container execution is unverified without Docker/CI.
- Re-import of all 14 fixtures returned `changed: 0` in Stage 2. A real Stage 4 embedding rebuild returned `embedded: 0, unchanged: 12` on a repeat run. No jobs API request or credit used through Stage 5.

## Environment and startup
- `README.md` has setup and run instructions. `docs/CI.md` documents the optional Compose path and workflow limits. `scripts/setup.ps1` installs packages and repairs `.venv` after Codex runtime updates.
- Local database must run in a separate terminal with `npm.cmd run db`. Then apply migrations/import, explicitly run `python -m backend.app.download_model` once and `python -m backend.app.rebuild_embeddings`, then run `npm.cmd run dev`. Restart the preview after backend code changes.
- `local_data/` and secrets are ignored by Git.

## Next stage
Stage 6 requires a separate user instruction. It is the bounded JSearch source audit and handoff, after which a JSearch key will be needed through secure local configuration. Keep provider calls disabled until then. Consider a pgvector-capable database before a large live index. Review relevance labels with a human and enlarge the corpus before tuning or making retrieval-quality claims.

## Future dependency
The bundled PostgreSQL does not include pgvector. Exact Python cosine over JSONB vectors is capped at 1,000 active internships and is only suitable for a small corpus. The 18 query judgments are agent-drafted and unreviewed. Job skills are unclassified mentions, source text spans are unavailable, and import time is not a posting date. A JSearch key is not needed for Stage 5. Source coverage remains unverified until an authorized, quota-bounded audit. No live jobs API calls have been made. Docker startup and GitHub Actions remain unverified on this machine.

## Resume protocol
Read this file and `AGENTS.md`, inspect the actual code, run relevant checks, work only on the next authorized stage, and update implementation, test results, blockers and next steps before stopping. Do not turn fixture results into live product claims.
