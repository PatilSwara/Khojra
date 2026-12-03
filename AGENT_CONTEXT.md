# Agent context

Updated: 2026-12-03 (Asia/Calcutta)

## User decisions
- Name: Khojra. Location: `C:\Projects\Khojra`.
- Build search, ranking and matching in stages; no chatbot.
- Package downloads are allowed. Jobs API calls remain disabled until the user authorizes live validation.
- Ask about material ambiguities rather than assuming. Tell the user when a JSearch key becomes necessary. Never request keys in chat; use secure local configuration.
- PostgreSQL is the database. Stage 2 uses its built-in full-text search; pgvector is planned for Stage 4.

## Stage status
Stage 1 complete. Stage 2 complete and awaiting review. Do not start Stage 3 without a further user instruction.

## Implemented
- Project-local PostgreSQL 17 via `embedded-postgres`, bound to `127.0.0.1:55432`, with separate application and test databases.
- Alembic migration for jobs, field constraints and GIN full-text index.
- Synthetic-only, idempotent importer with per-record error isolation; 14 fictional fixtures, 12 visible active internships.
- FastAPI keyword search, explicit filters, pagination, facets, detail and health endpoints. Search never calls a provider.
- React/TypeScript/Vite search interface, details dialog, responsive layout and a browser-local profile draft. Profile does not affect rankings yet.
- Python and npm dependencies installed and pinned. Setup script handles a changing bundled Python path; setup was run successfully on 2026-12-03.
- Python and frontend sources formatted; accidental frontend root-package link removed.
- Local Git repository initialized for a Stage 2 checkpoint.
- Live-import flag is rejected; no JSearch integration or key exists.

## Verification
- Backend: 16 passing pytest checks against local PostgreSQL, including import idempotence, full-text search, filters, unknown values and blocked external network.
- Browser: 3 passing Playwright checks for search/details/empty state, profile-draft persistence and mobile overflow; external hosts blocked.
- Frontend production build passed after formatting. Desktop and mobile screenshots inspected; no observed layout defect.
- Setup script completed; frontend and backend dependency installation succeeded without jobs API access.
- Re-import of all 14 fixtures returned `changed: 0`. No jobs API request or credit used.

## Environment and startup
- `README.md` has fresh setup and run instructions. `scripts/setup.ps1` installs packages and repairs `.venv` after Codex runtime updates.
- Local database must run in a separate terminal with `npm.cmd run db`. Then apply migration/import and run `npm.cmd run dev`.
- `local_data/` and secrets are ignored by Git.

## Next stage
Stage 3: eligibility across all relevant fields, transparent personalised ranking, evidence explanations, persistent profiles and saved jobs. Reuse current filters and clearly separate hard constraints, soft preferences and unknowns. Address stale-record display before any live listing is included.

## Future dependency
The bundled PostgreSQL works for Stage 2. Confirm pgvector availability before Stage 4; do not assume the embedded package includes it. Source coverage remains unverified until an authorized, quota-bounded JSearch audit. A JSearch key is not needed for Stage 3.

## Resume protocol
Read this file and `AGENTS.md`, inspect the actual code, run relevant checks, work only on the next authorized stage, and update implementation, test results, blockers and next steps before stopping. Do not turn fixture results into live product claims.
