# Khojra build specification
## Product
Students enter skills, graduation year, role preferences, locations, work mode, duration and stipend preferences through forms; search stored jobs; inspect ranked matches and evidence; save jobs; edit preferences. No chatbot, conversation memory, agent tools, generative LLM, automatic applications or resume generation.

## Architecture
React/TypeScript/Vite -> Python/FastAPI/Pydantic -> PostgreSQL with SQLAlchemy/Alembic and full-text search. Stage 4 stores pinned local embeddings in PostgreSQL JSONB and computes exact cosine in Python because the bundled database lacks pgvector; the user approved this small-corpus fallback. Move to pgvector or another bounded database vector index before claiming large-index performance. Modular monolith with sources, ingestion, profiles, eligibility, retrieval, ranking and evaluation. pytest/browser tests, Docker Compose and CI when available. Avoid unnecessary tables/services.

## Source candidate (not yet verified)
JSearch direct free plan; official references:
https://www.openwebninja.com/api/jsearch
https://github.com/OpenWeb-Ninja/openwebninja-skills/blob/main/openwebninja/apis/jsearch/README.md
Previously documented 200 credits/month, search-v2, country=in, language=en, employment_types=INTERN. Reverify schema, allowance, storage and attribution terms when online access is authorized. Pages may consume separate credits. Jooble India is fallback if inadequate; do not implement both unnecessarily.

## Offline development and API conservation
Default offline. No provider call from startup, UI, search, filters, migrations, tests, embeddings or evaluation. Live import requires explicit command plus enabled configuration flag. Scheduling disabled in development/CI. No API key required for fixtures. Separate fixture import, live import, embedding rebuild and evaluation commands.
When authorized, audit up to 10 credits across India-focused internship queries; initial total development cap 20 including retries/final smoke checks. Increasing cap needs approval. Dry-run planned calls; persistent ledger with transactional reservation prevents concurrent overspend. Count uncertain outcomes conservatively. Stop retrying auth/quota failures. Capture permitted sanitized snapshots privately once and replay; use synthetic schema fixtures otherwise. Never expose secrets or publicly redistribute restricted snapshots. Offline tests must reject external provider calls. Live smoke tests opt-in only; no deliberate live failure induction.
Audit unique relevant internships, India compatibility, missing fields, description completeness, duplicates and contamination. Do not infer coverage from provider counts. Missing credentials must not block offline work; mark live integration unverified.

## Data and ingestion
Use minimum tables for users/profiles, skills/preferences, jobs/source records, embeddings, saved jobs, ingestion and API usage. Add feedback/search logs only when justified. Migrations, relationships, constraints and indexes. Preserve source IDs/URLs/evidence, posting versus observed timestamps, status, content hashes and embedding version. Stipend currency/period separate. Unknown is not false or zero. Aggregator snippets are not full descriptions.
Validate/sanitize, normalize aliases (Bengaluru/Bangalore, Gurgaon/Gurugram, PostgreSQL/Postgres), avoid Java/JavaScript substring errors. Idempotent upserts; changed searchable content alone triggers embedding updates. Stable IDs and conservative URL/content deduplication; company/title/city alone insufficient. Isolate malformed records. Failed/partial imports never mass-expire; absence from query results is not closure. Document conservative stale status.

## Eligibility and matching
Hard requirements separate from preferences. Compatible/incompatible/unknown per field. Exclude explicit conflicts; show unknowns with strict-mode option. Remote not automatically worldwide. Missing duration/salary remains unknown. No silent filter relaxation. Skills absent from profile are not proven absent. Distinguish required/preferred/incidental skills.
Keyword baseline -> semantic baseline -> hybrid (e.g. reciprocal rank fusion) -> personalisation comparison. Same corpus, eligibility, candidate budgets and output limits. Filter in retrieval or over-retrieve adequately. Exact vectors first; approximate index only after measurement. Rank by relevance, skill/role fit, soft preferences and freshness with documented configurable weights. No hiring-probability percentages, sensitive traits or prestige proxies. Deterministic explanations reference evidence; never invent salary or requirements.

## UI and APIs
Search/results, profile editor, details, saved jobs. Responsive and keyboard accessible; loading/empty/error states, source/application links, freshness and unknowns. Profile, search, jobs, saved-jobs and health endpoints. Ingestion controls private. Authentication/ownership before real personal data; no shared production user.

## Testing
Ordinary tests use fixtures/snapshots and fake provider, no live requests. Real PostgreSQL/pgvector for DB integration once available. Cover normalization, constraints, ranking, explanations, quota accounting, migrations, upserts, persistence and ownership. Fake timeout/429/auth failures/schema changes/partial responses/quota exhaustion. Seed browser tests: profile -> search -> inspect -> save -> edit -> restore; provider disabled must not break search. Regression cases: Java/JavaScript, unknown pay/duration, restricted remote, graduation conflict, expired saved job, training ad, unsafe HTML, cross-user access, empty corpus, accidental provider calls. Do not repeatedly run successful checks without cause.

## Evaluation and evidence
Start 15-20 reviewed queries, expand to 50-100 with corpus diversity. Fixed local corpus, zero API calls. Label relevance 0-3 plus eligibility; agent labels provisional until reviewed. Pool results, randomize review order, group related queries in split. Tune on development and report held-out. Precision@5, nDCG@10, constraint violations, duplicates/known expiry, p50/p95 local latency, completeness and relevant jobs/credit. No unsupported recall or internet-wide coverage claims. Report if hybrid loses.
Compact report with retrieval comparison, personalization ablation, latency and completeness/yield figures from actual measurements. Record dataset sizes, dates, configs, limitations. Architecture and schema diagrams. Synthetic load data distinct from real jobs/users.

## Acceptance and handoff
Fresh documented setup with fixture mode and no key; migrations/tests pass; explicit quota-bounded live import; idempotence; correct eligibility/ownership; persistent saves/preferences; stored search survives outages; reproducible evaluations. Deliver setup/env template, context, source audit/credit balance, tests, scripts/report/figures, decisions, failures, demo, truthful resume bullets. Never claim unrun checks, live ingestion, deployment or users. Ask on material ambiguity; stop after each stage for review.
