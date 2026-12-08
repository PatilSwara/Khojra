"""Stage 4 retrieval contracts on synthetic PostgreSQL fixtures, without model calls."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app import retrieval
from backend.app.db import engine
from backend.app.embeddings import MODEL_KEY, document_hash
from backend.app.main import app
from backend.app.models import Job, JobEmbedding
from backend.app.rebuild_embeddings import rebuild


def vector(axis: int) -> list[float]:
    values = [0.0] * 384
    values[axis] = 1.0
    return values


def seed_embeddings(favorite: str = "fixture-012"):
    with Session(engine) as db:
        jobs = db.scalars(
            select(Job).where(Job.status != "closed", Job.is_internship.is_(True))
        ).all()
        for job in jobs:
            values = {
                "job_id": job.id,
                "model_key": MODEL_KEY,
                "content_hash": document_hash(job),
                "embedding": vector(0 if job.id == favorite else 1),
                "updated_at": datetime.now(timezone.utc),
            }
            statement = insert(JobEmbedding).values(**values)
            db.execute(
                statement.on_conflict_do_update(
                    index_elements=[JobEmbedding.job_id],
                    set_={
                        key: value for key, value in values.items() if key != "job_id"
                    },
                )
            )
        db.commit()


def browser():
    client = TestClient(app)
    assert client.post("/api/session").status_code == 200
    profile = client.get("/api/profile").json()
    profile["graduation_year"] = 2028
    assert client.put("/api/profile", json=profile).status_code == 200
    return client


def test_semantic_recovers_query_without_keyword_overlap(monkeypatch):
    seed_embeddings()
    monkeypatch.setattr(retrieval, "embed_query", lambda query: tuple(vector(0)))
    client = browser()
    keyword = client.get("/api/matches", params={"q": "pipeline creation"})
    assert keyword.status_code == 200
    assert keyword.json()["items"] == []
    semantic = client.get(
        "/api/matches", params={"q": "pipeline creation", "retrieval": "semantic"}
    )
    assert semantic.status_code == 200, semantic.text
    data = semantic.json()
    assert data["retrieval_mode"] == "semantic"
    assert data["items"][0]["job"]["id"] == "fixture-012"
    assert data["items"][0]["ranking"]["components"]["semantic"] == 30
    assert not {"fixture-003", "fixture-005", "fixture-006", "fixture-009"} & {
        item["job"]["id"] for item in data["items"]
    }
    assert all(
        item["eligibility"]["status"] != "incompatible" for item in data["items"]
    )
    hybrid = client.get(
        "/api/matches", params={"q": "pipeline creation", "retrieval": "hybrid"}
    )
    assert hybrid.status_code == 200
    assert hybrid.json()["items"][0]["job"]["id"] == "fixture-012"


def test_missing_embedding_is_explicit_and_does_not_change_keyword(monkeypatch):
    seed_embeddings()
    with Session(engine) as db:
        db.execute(delete(JobEmbedding).where(JobEmbedding.job_id == "fixture-012"))
        db.commit()
    monkeypatch.setattr(retrieval, "embed_query", lambda query: tuple(vector(0)))
    client = browser()
    for mode in ("semantic", "hybrid"):
        response = client.get("/api/matches", params={"q": "Python", "retrieval": mode})
        assert response.status_code == 503
        assert "rebuild_embeddings" in response.json()["detail"]
    assert client.get("/api/matches", params={"q": "Python"}).status_code == 200
    assert (
        client.get("/api/matches", params={"retrieval": "semantic"}).status_code == 422
    )
    assert (
        client.get("/api/matches", params={"retrieval": "invalid"}).status_code == 422
    )


def test_personalized_scan_stops_before_loading_a_large_corpus(monkeypatch):
    monkeypatch.setattr(retrieval, "MAX_EXACT_SCAN_JOBS", 5)
    client = browser()
    response = client.get("/api/matches", params={"q": "Python"})
    assert response.status_code == 503
    assert "limited to 5 stored internships" in response.json()["detail"]
    assert client.get("/api/search", params={"q": "Python"}).status_code == 200


def test_hybrid_uses_both_keyword_and_semantic_ranks(monkeypatch):
    seed_embeddings(favorite="fixture-002")
    monkeypatch.setattr(retrieval, "embed_query", lambda query: tuple(vector(0)))
    client = browser()
    params = {"q": "SQL", "page_size": 50}
    keyword_ids = {
        item["job"]["id"]
        for item in client.get("/api/matches", params=params).json()["items"]
    }
    assert "fixture-002" not in keyword_ids
    semantic = client.get(
        "/api/matches", params={**params, "retrieval": "semantic"}
    ).json()
    assert semantic["items"][0]["job"]["id"] == "fixture-002"
    hybrid = client.get("/api/matches", params={**params, "retrieval": "hybrid"}).json()
    hybrid_ids = [item["job"]["id"] for item in hybrid["items"]]
    assert "fixture-002" in hybrid_ids
    assert hybrid_ids[0] != "fixture-002"  # a listing found by both signals rises
    assert all("hybrid" in item["ranking"]["components"] for item in hybrid["items"])


def test_rebuild_only_changed_searchable_text(monkeypatch):
    monkeypatch.setattr(
        "backend.app.rebuild_embeddings.embed_documents",
        lambda jobs: [vector(0) for _ in jobs],
    )
    first = rebuild()
    assert first["active_internships"] == 12
    assert rebuild()["embedded"] == 0
    with Session(engine) as db:
        original = db.get(Job, "fixture-001")
        original_stipend = original.stipend_monthly_inr
        original_description = original.description
        db.execute(
            update(Job)
            .where(Job.id == "fixture-001")
            .values(stipend_monthly_inr=original_stipend + 1)
        )
        db.commit()
    try:
        assert rebuild()["embedded"] == 0
        with Session(engine) as db:
            db.execute(
                update(Job)
                .where(Job.id == "fixture-001")
                .values(description=original_description + " Searchable change.")
            )
            db.commit()
        assert rebuild()["embedded"] == 1
    finally:
        with Session(engine) as db:
            db.execute(
                update(Job)
                .where(Job.id == "fixture-001")
                .values(
                    description=original_description,
                    stipend_monthly_inr=original_stipend,
                )
            )
            db.commit()
        assert rebuild()["embedded"] == 1
