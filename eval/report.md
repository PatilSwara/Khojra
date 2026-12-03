# Offline retrieval comparison

Measured: 2026-12-04T03:00:39+05:30 (Asia/Kolkata).
Corpus: 12 fictional internships; 10 eligible or unknown for the fixed profile; 12 current embeddings.
Queries: 18 provisional, unreviewed judgments (11 development; 7 reserved).
Model: `Qdrant/bge-small-en-v1.5-onnx-Q@aa8f8b060edb00e03bfdd08813a2949946c8ba55`. Candidate budget: 50 per method. Jobs API calls: 0.

Grades are 0–3. Precision@5 counts grades 2–3 as relevant with five slots even when fewer than five jobs are relevant; nDCG@10 uses all grades. All three methods use the same eligibility filter, fixed profile and candidate budget. The separate raw `/api/search` page is not used as a quality comparator. No weights or model settings were tuned on the reserved queries.

## All queries

| Method | P@5 | nDCG@10 | P@5 after profile | nDCG@10 after profile | p50 ms | p95 ms | Violations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 0.089 | 0.335 | 0.089 | 0.335 | 2.9 | 3.8 | 0 |
| Semantic | 0.389 | 0.956 | 0.267 | 0.615 | 11.3 | 13.1 | 0 |
| Hybrid | 0.389 | 0.956 | 0.256 | 0.667 | 12.7 | 13.7 | 0 |

## Development queries

| Method | P@5 | nDCG@10 | P@5 after profile | nDCG@10 after profile | p50 ms | p95 ms | Violations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 0.073 | 0.282 | 0.073 | 0.282 | 2.9 | 5.7 | 0 |
| Semantic | 0.418 | 0.941 | 0.418 | 0.746 | 11.2 | 13.7 | 0 |
| Hybrid | 0.418 | 0.941 | 0.400 | 0.835 | 12.6 | 13.6 | 0 |

## Reserved queries

| Method | P@5 | nDCG@10 | P@5 after profile | nDCG@10 after profile | p50 ms | p95 ms | Violations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 0.114 | 0.419 | 0.114 | 0.419 | 2.9 | 3.0 | 0 |
| Semantic | 0.343 | 0.980 | 0.029 | 0.408 | 11.3 | 11.9 | 0 |
| Hybrid | 0.343 | 0.980 | 0.029 | 0.403 | 12.8 | 13.5 | 0 |

![Provisional retrieval quality](figures/retrieval_quality.png)

![Local retrieval latency](figures/retrieval_latency.png)

## What this run shows

- The fixed keyword baseline returned no result for 10 of 18 complete query phrases. Its PostgreSQL web-search behavior drives much of the observed gap.
- On these provisional labels, semantic raw nDCG@10 was 0.956 versus 0.335 for keyword. This is a fixture regression result, not evidence of live-search superiority.
- Hybrid raw nDCG@10 was 0.956; it did not improve on semantic alone here and had higher local latency.
- The fixed backend/data profile reduced query-only relevance after personalisation, especially on reserved frontend and QA queries. Query relevance and personal fit need separate human judgments before changing ranking weights.

## Interpretation and limits

- These are agent-drafted labels over fictional jobs. Human review and a larger diverse corpus are required before quality claims or weight tuning.
- The reserved split groups related frontend, Java and QA queries, but it is still small and unreviewed. Treat it as a regression check, not an unbiased generalization estimate.
- Exact cosine scans current vectors stored as PostgreSQL JSONB; pgvector is unavailable in the bundled database. There is no approximate index or large-index latency claim.
- Latency is a local warm-model, uncached-query snapshot. It includes retrieval and profile ordering, but excludes HTTP rendering and network time.
- No live jobs, user outcomes, source coverage or application success were measured. The model was downloaded from Hugging Face once; evaluation itself used its local cache and made no jobs API calls.

## Reproduce

Apply migrations, import the fixed fixtures, explicitly download the pinned model, rebuild embeddings, then run `python -m eval.run`. See the repository README for exact Windows commands. Detailed per-query ranks are in `results.json`.
