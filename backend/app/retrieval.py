"""Fair offline keyword, semantic and hybrid retrieval over one eligible corpus."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.embeddings import MODEL_KEY, cosine, document_hash, embed_query
from backend.app.matching import eligibility, match_job
from backend.app.models import Job, JobEmbedding
from backend.app.schemas import ProfileInput

RetrievalMode = Literal["keyword", "semantic", "hybrid"]
CANDIDATE_BUDGET = 50
RRF_CONSTANT = 60
MAX_EXACT_SCAN_JOBS = 1000


class EmbeddingsOutdated(RuntimeError):
    pass


class CorpusTooLarge(RuntimeError):
    pass


@dataclass
class Retrieved:
    job: Job
    eligibility: dict
    raw_score: float


def _eligible_jobs(db: Session, profile: ProfileInput, strict: bool):
    active = select(Job).where(Job.status != "closed", Job.is_internship.is_(True))
    count = db.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.status != "closed", Job.is_internship.is_(True))
    )
    if count > MAX_EXACT_SCAN_JOBS:
        raise CorpusTooLarge(
            f"Personalized retrieval is limited to {MAX_EXACT_SCAN_JOBS} stored internships "
            "until indexed vector search is available."
        )
    rows = db.scalars(active).all()
    eligible = {}
    for job in rows:
        result = eligibility(job, profile)
        if result["status"] == "incompatible" or (
            strict and result["status"] == "unknown"
        ):
            continue
        eligible[job.id] = (job, result)
    return eligible


def _ordered_ids(scores: dict[str, float], jobs: dict, limit: int) -> list[str]:
    return sorted(
        scores,
        key=lambda job_id: (
            -scores[job_id],
            jobs[job_id][0].title.casefold(),
            job_id,
        ),
    )[:limit]


def _keyword_scores(db: Session, query: str, jobs: dict) -> dict[str, float]:
    if not query:
        return {job_id: 0.0 for job_id in jobs}
    if not jobs:
        return {}
    text_query = func.websearch_to_tsquery("english", query)
    rank = func.ts_rank_cd(Job.search_document, text_query)
    rows = db.execute(
        select(Job.id, rank).where(
            Job.id.in_(jobs), Job.search_document.op("@@")(text_query)
        )
    ).all()
    return {job_id: float(score or 0.0) for job_id, score in rows}


def _semantic_scores(db: Session, query: str, jobs: dict) -> dict[str, float]:
    if not jobs:
        return {}
    indexed = {
        row.job_id: row
        for row in db.scalars(
            select(JobEmbedding).where(JobEmbedding.job_id.in_(jobs))
        ).all()
    }
    outdated = [
        job_id
        for job_id, (job, _) in jobs.items()
        if job_id not in indexed
        or indexed[job_id].model_key != MODEL_KEY
        or indexed[job_id].content_hash != document_hash(job)
    ]
    if outdated:
        raise EmbeddingsOutdated(
            f"{len(outdated)} eligible listing embeddings are missing or outdated. "
            "Run `python -m backend.app.rebuild_embeddings`."
        )
    query_vector = embed_query(query)
    try:
        return {
            job_id: cosine(query_vector, indexed[job_id].embedding) for job_id in jobs
        }
    except (TypeError, ValueError) as error:
        raise EmbeddingsOutdated(
            "Stored embeddings are invalid. Run `python -m backend.app.rebuild_embeddings`."
        ) from error


def retrieve(
    db: Session,
    profile: ProfileInput,
    query: str,
    mode: RetrievalMode,
    strict: bool = False,
    limit: int = CANDIDATE_BUDGET,
) -> list[Retrieved]:
    """Filter eligibility before a fixed top-K retrieval for each method."""
    query = query.strip()
    if mode in {"semantic", "hybrid"} and not query:
        raise ValueError("Enter a search query for semantic or hybrid retrieval")
    jobs = _eligible_jobs(db, profile, strict)
    keyword = _keyword_scores(db, query, jobs) if mode != "semantic" else {}
    semantic = _semantic_scores(db, query, jobs) if mode != "keyword" else {}
    if mode == "keyword":
        scores = keyword
    elif mode == "semantic":
        scores = semantic
    else:
        keyword_ids = _ordered_ids(keyword, jobs, limit)
        semantic_ids = _ordered_ids(semantic, jobs, limit)
        scores = {}
        for ids in (keyword_ids, semantic_ids):
            for rank, job_id in enumerate(ids, 1):
                scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (RRF_CONSTANT + rank)
    return [
        Retrieved(jobs[job_id][0], jobs[job_id][1], scores[job_id])
        for job_id in _ordered_ids(scores, jobs, limit)
    ]


def personalized_order(
    candidates: list[Retrieved],
    profile: ProfileInput,
    mode: RetrievalMode,
    saved_ids: set[str] | None = None,
) -> list[tuple[Retrieved, dict]]:
    """Apply the same profile score to each retrieval method's top-K set."""
    saved_ids = saved_ids or set()
    maximum = max((max(0.0, item.raw_score) for item in candidates), default=0.0)
    ordered = []
    for item in candidates:
        relative = max(0.0, item.raw_score) / maximum if maximum else 0.0
        match = match_job(
            item.job,
            profile,
            relative,
            item.job.id in saved_ids,
            item.eligibility,
            retrieval_component=mode,
        )
        ordered.append((item, match))
    ordered.sort(
        key=lambda pair: (
            -pair[1]["ranking"]["score"],
            pair[0].job.title.casefold(),
            pair[0].job.id,
        )
    )
    return ordered
