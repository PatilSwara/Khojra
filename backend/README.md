# Backend

Stage 3 provides the FastAPI keyword-search baseline, persisted local demo profiles and saved jobs, deterministic eligibility and ranking, PostgreSQL migrations, and a synthetic-only importer.

Endpoints: `/api/health`, `/api/facets`, `/api/search`, `/api/jobs/{id}`, `/api/session`, `/api/profile`, `/api/matches` and `/api/saved-jobs`. Start a local session before using profile, matches or saves. The anonymous cookie is a demo identity, not production authentication. Matching currently scans the small stored corpus in memory. See the repository README for setup, scoring and checks. No live provider integration exists.
