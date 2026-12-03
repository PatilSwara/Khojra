"""Offline profile, personalised matching, and saved-job routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import delete, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.matching import eligibility, match_job
from backend.app.models import Job, SavedJob, UserProfile
from backend.app.schemas import ProfileInput
from backend.app.sessions import current_user_id, get_db, open_session, verify_origin

router = APIRouter()
INTERNAL_JOB_FIELDS = {"search_document", "skill_text", "content_hash"}


def public_job(job: Job) -> dict:
    return {
        field.name: getattr(job, field.name)
        for field in Job.__table__.columns
        if field.name not in INTERNAL_JOB_FIELDS
    }


def profile_data(row: UserProfile) -> dict:
    return {name: getattr(row, name) for name in ProfileInput.model_fields}


def owned_profile(db: Session, user_id) -> UserProfile:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        raise HTTPException(404, "Profile not found")
    return profile


@router.post("/session", dependencies=[Depends(verify_origin)])
def session(request: Request, response: Response, db: Session = Depends(get_db)):
    return open_session(request, response, db)


@router.get("/profile")
def get_profile(user_id=Depends(current_user_id), db: Session = Depends(get_db)):
    return profile_data(owned_profile(db, user_id))


@router.put("/profile", dependencies=[Depends(verify_origin)])
def put_profile(
    body: ProfileInput,
    user_id=Depends(current_user_id),
    db: Session = Depends(get_db),
):
    profile = owned_profile(db, user_id)
    for name, value in body.model_dump().items():
        setattr(profile, name, value)
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    return profile_data(profile)


@router.get("/matches")
def matches(
    q: str = Query("", max_length=200),
    strict: bool = False,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(10, ge=1, le=50),
    user_id=Depends(current_user_id),
    db: Session = Depends(get_db),
):
    profile = ProfileInput.model_validate(profile_data(owned_profile(db, user_id)))
    query_text = q.strip()
    text_query = func.websearch_to_tsquery("english", query_text)
    raw_rank = (
        func.ts_rank_cd(Job.search_document, text_query).label("raw_rank")
        if query_text
        else literal(0.0).label("raw_rank")
    )
    conditions = [Job.status != "closed", Job.is_internship.is_(True)]
    if query_text:
        conditions.append(Job.search_document.op("@@")(text_query))
    # Stage 3 scans the stored keyword matches before ranking. This is correct for
    # the small offline corpus, but needs bounded retrieval for a large live index.
    rows = db.execute(select(Job, raw_rank).where(*conditions)).all()
    eligible_rows = []
    for job, raw_score in rows:
        result = eligibility(job, profile)
        status = result["status"]
        if status == "incompatible" or (strict and status == "unknown"):
            continue
        eligible_rows.append((job, raw_score, result))
    maximum_rank = max((float(rank or 0) for _, rank, _ in eligible_rows), default=0.0)
    saved_ids = set(
        db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user_id)).all()
    )
    results = []
    for job, raw_score, eligibility_result in eligible_rows:
        relative = float(raw_score or 0) / maximum_rank if maximum_rank else 0.0
        result = match_job(
            job, profile, relative, job.id in saved_ids, eligibility_result
        )
        results.append({"job": public_job(job), **result})
    results.sort(
        key=lambda result: (
            -result["ranking"]["score"],
            result["job"]["title"].casefold(),
            result["job"]["id"],
        )
    )
    start = (page - 1) * page_size
    return {
        "items": results[start : start + page_size],
        "total": len(results),
        "page": page,
        "page_size": page_size,
        "mode": "personalized-keyword",
        "synthetic": True,
        "score_note": "Relative ordering score, not a hiring probability.",
        "scope_note": "Stage 3 ranks all matching stored jobs in memory; large-index retrieval is a later stage.",
    }


@router.get("/saved-jobs")
def saved_jobs(user_id=Depends(current_user_id), db: Session = Depends(get_db)):
    jobs = db.scalars(
        select(Job)
        .join(SavedJob, SavedJob.job_id == Job.id)
        .where(SavedJob.user_id == user_id)
        .order_by(SavedJob.saved_at.desc(), Job.id)
    ).all()
    return {"items": [public_job(job) for job in jobs]}


@router.put("/saved-jobs/{job_id}", dependencies=[Depends(verify_origin)])
def save_job(
    job_id: str, user_id=Depends(current_user_id), db: Session = Depends(get_db)
):
    if db.get(Job, job_id) is None:
        raise HTTPException(404, "Job not found")
    statement = (
        insert(SavedJob)
        .values(user_id=user_id, job_id=job_id, saved_at=datetime.now(timezone.utc))
        .on_conflict_do_nothing(index_elements=[SavedJob.user_id, SavedJob.job_id])
    )
    db.execute(statement)
    db.commit()
    return {"job_id": job_id, "saved": True}


@router.delete("/saved-jobs/{job_id}", dependencies=[Depends(verify_origin)])
def remove_saved_job(
    job_id: str, user_id=Depends(current_user_id), db: Session = Depends(get_db)
):
    db.execute(
        delete(SavedJob).where(SavedJob.user_id == user_id, SavedJob.job_id == job_id)
    )
    db.commit()
    return {"job_id": job_id, "saved": False}
