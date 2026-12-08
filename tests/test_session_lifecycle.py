"""Local demo data ownership, deletion and expiry cleanup."""

import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.main import app
from backend.app.models import DemoUser, SavedJob, UserProfile
from backend.app.prune_sessions import prune_expired
from backend.app.schemas import ProfileInput


def start_demo():
    client = TestClient(app)
    response = client.post("/api/session")
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=lax" in response.headers["set-cookie"].lower()
    return client


def test_reset_deletes_only_the_current_profile_and_saves():
    first, second = start_demo(), start_demo()
    token = first.cookies.get("khojra_session")
    digest = hashlib.sha256(token.encode()).hexdigest()
    first_profile = first.get("/api/profile").json()
    first_profile["skills"] = ["Python", "SQL"]
    assert first.put("/api/profile", json=first_profile).status_code == 200
    assert first.put("/api/saved-jobs/fixture-001").status_code == 200
    assert second.put("/api/saved-jobs/fixture-014").status_code == 200

    blocked = first.delete("/api/session", headers={"Origin": "https://other.example"})
    assert blocked.status_code == 403
    assert first.get("/api/profile").json()["skills"] == ["Python", "SQL"]

    deleted = first.delete("/api/session")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert "max-age=0" in deleted.headers["set-cookie"].lower()
    assert first.get("/api/profile").status_code == 401
    with Session(engine) as db:
        assert (
            db.scalar(select(DemoUser).where(DemoUser.session_hash == digest)) is None
        )
    assert [job["id"] for job in second.get("/api/saved-jobs").json()["items"]] == [
        "fixture-014"
    ]

    assert first.post("/api/session").status_code == 200
    assert first.get("/api/profile").json()["skills"] == []
    assert first.get("/api/saved-jobs").json()["items"] == []


def test_explicit_prune_removes_expired_and_keeps_active():
    now = datetime.now(timezone.utc)
    expired_id, active_id = uuid4(), uuid4()
    with Session(engine) as db:
        for user_id, expiry in [
            (expired_id, now - timedelta(days=1)),
            (active_id, now + timedelta(days=1)),
        ]:
            db.add(
                DemoUser(
                    id=user_id,
                    session_hash=hashlib.sha256(str(user_id).encode()).hexdigest(),
                    created_at=now - timedelta(days=2),
                    expires_at=expiry,
                )
            )
            db.add(
                UserProfile(
                    user_id=user_id,
                    **ProfileInput().model_dump(),
                    updated_at=now,
                )
            )
        db.add(SavedJob(user_id=expired_id, job_id="fixture-001", saved_at=now))
        db.commit()
    try:
        result = prune_expired(now)
        assert result["expired_sessions_removed"] >= 1
        assert result["provider_calls"] == 0
        with Session(engine) as db:
            assert db.get(DemoUser, expired_id) is None
            assert db.get(UserProfile, expired_id) is None
            assert (
                db.scalar(select(SavedJob).where(SavedJob.user_id == expired_id))
                is None
            )
            assert db.get(DemoUser, active_id) is not None
    finally:
        with Session(engine) as db:
            db.execute(delete(DemoUser).where(DemoUser.id == active_id))
            db.commit()


def test_new_browser_session_prunes_expired_data_without_a_scheduler():
    now = datetime.now(timezone.utc)
    expired_id = uuid4()
    with Session(engine) as db:
        db.add(
            DemoUser(
                id=expired_id,
                session_hash=hashlib.sha256(str(expired_id).encode()).hexdigest(),
                created_at=now - timedelta(days=31),
                expires_at=now - timedelta(days=1),
            )
        )
        db.add(
            UserProfile(
                user_id=expired_id, **ProfileInput().model_dump(), updated_at=now
            )
        )
        db.add(SavedJob(user_id=expired_id, job_id="fixture-001", saved_at=now))
        db.commit()
    start_demo()
    with Session(engine) as db:
        assert db.get(DemoUser, expired_id) is None
        assert db.get(UserProfile, expired_id) is None
        assert db.scalar(select(SavedJob).where(SavedJob.user_id == expired_id)) is None
