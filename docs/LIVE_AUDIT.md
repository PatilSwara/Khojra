# JSearch source audit

Measured 8 December 2026 (India time). This is a bounded test of JSearch `/search-v2` for Khojra's India internship search. It measures first-page results for eight fixed queries, not India-wide recall, application success or how often listings are truly open.

## What was run

- Eight one-page queries: software engineering India, backend Bengaluru, frontend Bengaluru, AI/ML India, data science India, QA automation India, software engineering Gurugram and remote software engineering India.
- Provider calls were made only through explicit manual audit runs. Search, matching, tests, startup and report generation used stored PostgreSQL data and made no provider calls.
- Nine credits were reserved. A test isolation error destroyed the saved snapshot for the first call; that credit remains counted, its rows are excluded from snapshot-backed metrics, and the query was recaptured under a new plan key. All eight recaptured/follow-up pages pass their ledger SHA-256 checks. Tests now use isolated snapshots, and capture files are write-once.

## Measured yield

| Metric | Result |
| --- | ---: |
| Verified query pages | 8 |
| Reserved credits, including lost first page | 9 |
| Rows returned by verified pages | 65 |
| Unique mechanically importable candidates across verified pages | 61 |
| Exact duplicate application URLs | 3 |
| Rows rejected as not an internship | 1 |
| Possible repeats with identical company, title and description but different URLs | 2 |
| Source listings stored in PostgreSQL | 65 |

The stored count includes four records from the original call that were absent from the recapture. Their first-page snapshot is missing, so they are not included in the 61-candidate verified yield. “Importable” means a record passed basic field checks. It does not mean that the employer, opening, application link, stipend or candidate eligibility was verified.

| Query | Returned | New within verified audit |
| --- | ---: | ---: |
| Software engineering in India | 10 | 10 |
| Backend in Bengaluru | 4 | 3 |
| Frontend in Bengaluru | 1 | 1 |
| AI/ML in India | 10 | 10 |
| Data science in India | 10 | 10 |
| QA automation in India | 10 | 9 |
| Software engineering in Gurugram | 10 | 8 |
| Remote software engineering in India | 10 | 10 |

## Field quality

- All 61 verified candidates had descriptions of at least 200 characters, a publisher and a provider posting date. Those are useful for text search, but the posting date is not proof that applications remain open.
- 49/61 had an explicit India country field; 12/61 did not. Country of posting is not proof of applicant eligibility.
- 0/61 had a structured monthly INR stipend; 0/61 had structured required or preferred technology arrays. Khojra detected technology mentions in title/description for 39/61, but a mention is not necessarily a requirement.
- Seven listings had an explicit city in the title that disagreed with JSearch's structured city. Khojra stores their location as unknown instead of relying on the conflicting city.
- The remote query returned ten rows, yet none had `job_is_remote=true` or an India country value. None supplied a structured work arrangement. Khojra does not label these as confirmed remote India opportunities.
- Manual source checks found a passed application deadline, a past internship period, conflicting remote/on-site text, aggregator salary estimates and plausible repeated postings. Some source pages displayed listing content; others were inaccessible to the web reader. Neither result proves an application can be completed. The dated private review is in `local_data/jsearch/link-review.md`.

## Product result

The audited source is usable for a **text-rich discovery prototype**. It is weak as the sole basis for precise stipend, work-mode, location or eligibility filters. Khojra therefore keeps unsupported fields unknown, labels source listings unverified and separates its fictional demo records from stored source records. Search and matching never fetch jobs during a user request.

In the audit workspace, the pinned local BGE-small model had embeddings for all 65 stored source listings and 12 active fictional fixtures. An offline smoke check passed raw search, keyword/semantic/hybrid matching, a source listing detail and saving that listing. Backend tests passed 50/50; the mocked browser suite passed 14/14. The search quality labels and nDCG figures elsewhere in the project use agent-drafted fictional fixtures, not this source sample or human judgments.

## Regenerate from retained local snapshots

With the original audit database and retained snapshots available, `python -m backend.app.live_report` regenerates the private report and yield figure from checksum-verified pages. `python -m backend.app.rebuild_embeddings` refreshes vectors from the pinned local model. The snapshots and source listings are not included in this repository, so a fresh clone cannot reproduce these audit counts without collecting its own sample. The default `python -m backend.app.live_audit --limit 8` is a zero-call plan preview. Provider execution requires a separate explicit audit command; ordinary application paths remain offline.

## Limits and follow-up

Before claiming reliable live recommendations, collect human relevance judgments on real listings, verify application links and expiry, establish a trustworthy source for pay/work mode/eligibility, and handle near-duplicates across different URLs. Exact cosine over PostgreSQL JSONB vectors is capped at 1,000 active internships; an indexed vector backend is needed before scaling. No deployment, real-user adoption or production reliability claim follows from this audit.
