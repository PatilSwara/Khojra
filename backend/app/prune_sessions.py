"""Explicitly remove expired local demo sessions and their saved data."""

import json
from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.app.db import engine
from backend.app.models import DemoUser


def prune_expired(now: datetime | None = None) -> dict:
    cutoff = now or datetime.now(timezone.utc)
    with Session(engine) as db:
        removed = db.scalars(
            delete(DemoUser).where(DemoUser.expires_at <= cutoff).returning(DemoUser.id)
        ).all()
        db.commit()
    return {"expired_sessions_removed": len(removed), "provider_calls": 0}


if __name__ == "__main__":
    print(json.dumps(prune_expired(), indent=2))
