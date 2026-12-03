# Agent context

Updated: 2026-12-03 (Asia/Calcutta)

## User decisions
- Name: Khojra. Location: `C:\Projects\Khojra`.
- Build search, ranking and matching in stages; no chatbot.
- Package downloads are allowed. Jobs API calls remain disabled until the user authorizes live validation.
- Ask about material ambiguities rather than assuming. Tell the user when a JSearch key becomes necessary. Never request keys in chat; use secure local configuration.
- PostgreSQL is the database. Stage 2 uses its built-in full-text search; pgvector is planned for Stage 4.

## Stage status
Stages 1, 2 and 3 complete. Stage 3 matching was authorized by the user's "next" instruction. Stop for review here; do not begin Stage 4 without another user instruction.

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
- Python and npm dependencies installed and pinned. Setup script handles a changing bundled Python path; setup was run successfully on 2026-12-03.
- Python and frontend sources formatted; accidental frontend root-package link removed.
- Local Git repository with Stage 2 and Stage 3 checkpoints.
- Live-import flag is rejected; no JSearch integration or key exists.

## Verification
- Backend: 27 passing pytest checks against local PostgreSQL, including Stage 2 checks plus profile persistence, eligibility, unknown/strict behavior, ranking evidence, saved-job ownership and origin checks.
- Browser: 5 passing Playwright checks with local mocked API responses and external hosts blocked. They cover match details, profile saving and hard-toggle behavior, keyword baseline and saved closed jobs, save-error handling and mobile layout.
- Real UI-to-API smoke flow passed against the local PostgreSQL database: save profile -> inspect match evidence -> save job -> reload persisted save -> switch to keyword baseline. Zero external requests.
- Frontend production build passed. Desktop and mobile Stage 3 screenshots inspected; no observed layout defect.
- Setup script completed; frontend and backend dependency installation succeeded without jobs API access.
- Re-import of all 14 fixtures returned `changed: 0` in Stage 2. No jobs API request or credit used in Stage 3 either.

## Environment and startup
- `README.md` has fresh setup and run instructions. `scripts/setup.ps1` installs packages and repairs `.venv` after Codex runtime updates.
- Local database must run in a separate terminal with `npm.cmd run db`. Then apply migration/import and run `npm.cmd run dev`. Restart the preview after backend code changes; a Stage 2 process left running will not expose Stage 3 routes.
- `local_data/` and secrets are ignored by Git.

## Next stage
Stage 4: verify pgvector availability, choose an offline embedding model, add semantic and hybrid retrieval, and compare against the fixed keyword baseline on reviewed local queries. Preserve identical corpus, eligibility rules and evaluation budgets. Stop after that stage for review.

## Future dependency
The bundled PostgreSQL works through Stage 3. Do not assume it includes pgvector. Current matching scans all stored keyword hits in memory, appropriate for 14 fixtures but not a large live index. Job skills are unclassified mentions, source text spans are unavailable, and import time is not a posting date. A JSearch key is not needed for Stage 3. Source coverage remains unverified until an authorized, quota-bounded audit. No live jobs API calls have been made.

## Resume protocol
Read this file and `AGENTS.md`, inspect the actual code, run relevant checks, work only on the next authorized stage, and update implementation, test results, blockers and next steps before stopping. Do not turn fixture results into live product claims.
