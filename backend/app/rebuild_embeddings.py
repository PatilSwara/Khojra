"""Explicit offline rebuild of changed listing embeddings in PostgreSQL."""

import json
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.embeddings import MODEL_KEY, document_hash, embed_documents
from backend.app.models import Job, JobEmbedding


def rebuild() -> dict:
    with Session(engine) as db:
        jobs = db.scalars(
            select(Job)
            .where(Job.status != "closed", Job.is_internship.is_(True))
            .order_by(Job.id)
        ).all()
        existing = {row.job_id: row for row in db.scalars(select(JobEmbedding)).all()}
        pending = [
            job
            for job in jobs
            if job.id not in existing
            or existing[job.id].model_key != MODEL_KEY
            or existing[job.id].content_hash != document_hash(job)
        ]
        vectors = embed_documents(pending) if pending else []
        if len(vectors) != len(pending):
            raise RuntimeError("Embedding model returned fewer vectors than listings")
        active_ids = {job.id for job in jobs}
        removed = sum(job_id not in active_ids for job_id in existing)
        if active_ids:
            db.execute(
                delete(JobEmbedding).where(JobEmbedding.job_id.not_in(active_ids))
            )
        else:
            db.execute(delete(JobEmbedding))
        for job, vector in zip(pending, vectors):
            now = datetime.now(timezone.utc)
            values = {
                "job_id": job.id,
                "model_key": MODEL_KEY,
                "content_hash": document_hash(job),
                "embedding": vector,
                "updated_at": now,
            }
            statement = insert(JobEmbedding).values(**values)
            statement = statement.on_conflict_do_update(
                index_elements=[JobEmbedding.job_id],
                set_={key: value for key, value in values.items() if key != "job_id"},
            )
            db.execute(statement)
        db.commit()
    return {
        "active_internships": len(jobs),
        "embedded": len(pending),
        "unchanged": len(jobs) - len(pending),
        "removed": removed,
        "model": MODEL_KEY,
        "provider_calls": 0,
    }


if __name__ == "__main__":
    print(json.dumps(rebuild(), indent=2))
