# Stage 4 decisions

Recorded 2026-12-04 (Asia/Kolkata).

## Storage and search

The embedded PostgreSQL 17 build has no `vector` extension, and this machine has no configured C++ compiler or Docker runtime. The user chose to store 384-dimensional embeddings in PostgreSQL JSONB and run exact cosine scoring over the tiny stored corpus. This preserves a real SQL-backed embedding lifecycle and lets us compare retrieval methods offline. It is an explicit scale limit: a live jobs index needs bounded database vector retrieval before production use.

Eligibility runs before retrieval. Keyword, semantic and hybrid use the same active internship corpus, profile, strict flag and top-50 output budget. Hybrid uses reciprocal rank fusion with constant 60. No approximate index is claimed.

## Model lifecycle

The user selected BGE small. `fastembed==0.9.1` uses the quantized 384-dimensional `Qdrant/bge-small-en-v1.5-onnx-Q` model, pinned to revision `aa8f8b060edb00e03bfdd08813a2949946c8ba55`. An explicit command downloads it once under ignored `local_data/models/`. Startup, query embedding, rebuild and evaluation only use this local revision. Model files and credentials are not committed.

The embedding input contains title, role, listed skills, location, work mode and description. Company identity is excluded as a ranking signal. A SHA-256 hash of that text controls rebuilds, so a stipend-only edit does not recompute an embedding. The stored model key prevents mixing versions.

## Evaluation

The 18 query judgments were drafted from fictional fixtures by the agent and have **not** been reviewed by a human. Eleven queries are for development and seven related frontend, Java and QA queries are reserved. All three retrieval methods use the same eligibility rules and labels. The separate unpersonalized `/api/search` view is not used as a like-for-like metric comparator.

The [measured report](../eval/report.md) gives Precision@5, nDCG@10, local p50/p95 latency, a profile-ranking ablation and per-query results. It records where hybrid loses or fails to improve. These values are regression evidence for this synthetic corpus only, not a resume claim about live coverage, users or application outcomes.
