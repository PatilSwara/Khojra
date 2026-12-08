import os
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from sqlalchemy import select, func, or_, text
from backend.app.db import engine
from backend.app.models import Job


@asynccontextmanager
async def lifespan(app):
    if os.getenv("KHOJRA_ALLOW_LIVE_IMPORT", "false").lower() != "false":
        raise RuntimeError(
            "Live imports are available only through the explicit audit CLI"
        )
    yield


app = FastAPI(title="Khojra local search and matching", lifespan=lifespan)
FIELDS = [
    c
    for c in Job.__table__.columns
    if c.name
    not in {
        "search_document",
        "skill_text",
        "content_hash",
        "source_id",
        "source_id_hash",
    }
]


@app.get("/api/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        live = connection.execute(
            select(func.count()).select_from(Job).where(Job.synthetic.is_(False))
        ).scalar_one()
    return {
        "status": "ok",
        "mode": "stored-offline" if live else "synthetic-offline",
        "provider_calls": 0,
    }


@app.get("/api/facets")
def facets():
    with engine.connect() as connection:
        locations = (
            connection.execute(
                select(Job.location)
                .where(Job.status != "closed", Job.is_internship.is_(True))
                .distinct()
                .order_by(Job.location)
            )
            .scalars()
            .all()
        )
    return {
        "locations": locations,
        "roles": ["backend", "frontend", "data", "ai", "software", "qa"],
    }


@app.get("/api/search")
def search(
    q: str = Query("", max_length=200),
    location: str = Query("", max_length=80),
    role: str = Query("", max_length=30),
    work_mode: Literal["", "onsite", "remote", "hybrid"] = "",
    max_duration: int | None = Query(None, ge=1, le=24),
    min_stipend: int | None = Query(None, ge=0, le=1000000),
    include_unknown: bool = True,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(10, ge=1, le=50),
):
    filters = [Job.status != "closed", Job.is_internship.is_(True)]
    query = func.websearch_to_tsquery("english", q.strip())
    score = func.ts_rank_cd(Job.search_document, query) if q.strip() else None
    if q.strip():
        filters.append(Job.search_document.op("@@")(query))
    if location:
        location = {"Bangalore": "Bengaluru", "Gurgaon": "Gurugram"}.get(
            location, location
        )
        filters.append(Job.location == location)
    if role:
        filters.append(Job.role == role)
    if work_mode:
        filters.append(Job.work_mode == work_mode)
    for column, value, comparison in [
        (Job.duration_months, max_duration, "max"),
        (Job.stipend_monthly_inr, min_stipend, "min"),
    ]:
        if value is not None:
            condition = column <= value if comparison == "max" else column >= value
            filters.append(
                or_(condition, column.is_(None)) if include_unknown else condition
            )
    stmt = select(*FIELDS).where(*filters)
    if score is not None:
        stmt = stmt.order_by(score.desc())
    stmt = (
        stmt.order_by(Job.title, Job.id).limit(page_size).offset((page - 1) * page_size)
    )
    with engine.connect() as connection:
        total = connection.execute(
            select(func.count()).select_from(Job).where(*filters)
        ).scalar_one()
        live = connection.execute(
            select(func.count())
            .select_from(Job)
            .where(*filters, Job.synthetic.is_(False))
        ).scalar_one()
        rows = connection.execute(stmt).mappings().all()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "mode": "keyword",
        "synthetic": live == 0,
    }


@app.get("/api/jobs/{job_id}")
def detail(job_id: str):
    with engine.connect() as connection:
        row = (
            connection.execute(select(*FIELDS).where(Job.id == job_id))
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Job not found")
    return dict(row)


from backend.app.matching_routes import router as matching_router

app.include_router(matching_router, prefix="/api")
