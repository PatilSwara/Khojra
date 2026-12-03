# Backend

Stage 4 adds pinned local BGE embeddings, exact semantic search, reciprocal-rank hybrid retrieval and an explicit changed-text embedding rebuild to the Stage 3 API. The bundled PostgreSQL has no pgvector, so embeddings live in JSONB and exact cosine is calculated for the small fixture corpus. This is an offline prototype, not a large-index design.

Endpoints: `/api/health`, `/api/facets`, `/api/search`, `/api/jobs/{id}`, `/api/session`, `/api/profile`, `/api/matches` and `/api/saved-jobs`. Start a local session before profile, matches or saves. `/api/matches?retrieval=keyword|semantic|hybrid` defaults to keyword; semantic and hybrid require a nonblank query and current embeddings, otherwise return an explicit error. `/api/search` remains the unpersonalized raw baseline. The anonymous cookie is a demo identity, not production authentication. See the repository README for setup, scoring and checks. No live provider integration exists.
