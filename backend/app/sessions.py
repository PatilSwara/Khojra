"""Opaque, browser-bound sessions for this local-only demo."""

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db import engine
from backend.app.models import DemoUser, UserProfile
from backend.app.schemas import ProfileInput

COOKIE_NAME = "khojra_session"
SESSION_AGE_SECONDS = 30 * 24 * 60 * 60
SessionFactory = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    with SessionFactory() as db:
        yield db


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_origin(request: Request):
    # Browser writes carry Origin. Direct local test clients may omit it.
    origin = request.headers.get("origin")
    allowed = os.getenv(
        "KHOJRA_ALLOWED_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
    if origin and origin not in {item.strip() for item in allowed}:
        raise HTTPException(403, "Origin is not allowed")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests are not allowed")


def _valid_user(db: Session, token: str | None) -> DemoUser | None:
    if not token:
        return None
    user = db.scalar(select(DemoUser).where(DemoUser.session_hash == _digest(token)))
    if user is None or user.expires_at <= datetime.now(timezone.utc):
        return None
    return user


def current_user_id(request: Request, db: Session = Depends(get_db)):
    user = _valid_user(db, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(401, "Start a local demo session first")
    return user.id


def open_session(request: Request, response: Response, db: Session):
    # No scheduler: a normal browser session start clears expired local demo data.
    db.execute(
        delete(DemoUser).where(DemoUser.expires_at <= datetime.now(timezone.utc))
    )
    db.commit()
    user = _valid_user(db, request.cookies.get(COOKIE_NAME))
    if user is None:
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        user = DemoUser(
            id=uuid4(),
            session_hash=_digest(token),
            created_at=now,
            expires_at=now + timedelta(seconds=SESSION_AGE_SECONDS),
        )
        profile = ProfileInput()
        db.add(user)
        db.add(UserProfile(user_id=user.id, **profile.model_dump(), updated_at=now))
        db.commit()
    else:
        token = request.cookies[COOKIE_NAME]
    remaining = max(
        0, int((user.expires_at - datetime.now(timezone.utc)).total_seconds())
    )
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=remaining,
        httponly=True,
        samesite="lax",
        secure=os.getenv("KHOJRA_COOKIE_SECURE", "false").lower() == "true",
        path="/api",
    )
    return {"mode": "anonymous-local-demo"}


def clear_session_cookie(response: Response):
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/api",
        httponly=True,
        samesite="lax",
        secure=os.getenv("KHOJRA_COOKIE_SECURE", "false").lower() == "true",
    )
