"""Offline profile, personalised matching, and saved-job routes."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.embeddings import MODEL_KEY, ModelUnavailable
from backend.app.models import DemoUser, Job, SavedJob, UserProfile
from backend.app.retrieval import (
    CANDIDATE_BUDGET,
    CorpusTooLarge,
    EmbeddingsOutdated,
    personalized_order,
    retrieve,
)
from backend.app.schemas import ProfileInput
from backend.app.sessions import (
    clear_session_cookie,
    current_user_id,
    get_db,
    open_session,
    verify_origin,
)

router = APIRouter()
INTERNAL_JOB_FIELDS = {
    "search_document",
    "skill_text",
    "content_hash",
    "source_id",
    "source_id_hash",
}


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


@router.delete("/session", dependencies=[Depends(verify_origin)])
def delete_session(
    response: Response,
    user_id=Depends(current_user_id),
    db: Session = Depends(get_db),
):
    db.execute(delete(DemoUser).where(DemoUser.id == user_id))
    db.commit()
    clear_session_cookie(response)
    return {"deleted": True}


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
    retrieval: Literal["keyword", "semantic", "hybrid"] = "keyword",
    strict: bool = False,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(10, ge=1, le=50),
    user_id=Depends(current_user_id),
    db: Session = Depends(get_db),
):
    profile = ProfileInput.model_validate(profile_data(owned_profile(db, user_id)))
    query_text = q.strip()
    try:
        candidates = retrieve(db, profile, query_text, retrieval, strict)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except (ModelUnavailable, EmbeddingsOutdated, CorpusTooLarge) as error:
        raise HTTPException(503, str(error)) from error
    saved_ids = set(
        db.scalars(select(SavedJob.job_id).where(SavedJob.user_id == user_id)).all()
    )
    results = [
        {"job": public_job(item.job), **match}
        for item, match in personalized_order(candidates, profile, retrieval, saved_ids)
    ]
    start = (page - 1) * page_size
    return {
        "items": results[start : start + page_size],
        "total": len(results),
        "page": page,
        "page_size": page_size,
        "mode": f"personalized-{retrieval}",
        "retrieval_mode": retrieval,
        "candidate_budget": CANDIDATE_BUDGET,
        "embedding_model": MODEL_KEY if retrieval != "keyword" else None,
        "synthetic": all(result["job"]["synthetic"] for result in results),
        "score_note": "Relative ordering points within this method, not a hiring probability or a cross-method score.",
        "retrieval_note": (
            "Semantic similarity finds related wording; it does not prove skills or eligibility."
            if retrieval != "keyword"
            else "Keyword retrieval uses the stored listing text."
        ),
        "scope_note": "Exact retrieval is capped at 1000 stored internships and retains up to 50 candidates; a larger live index needs database vector indexing.",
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
