import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    company: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    skills: Mapped[list] = mapped_column(JSONB)
    skill_text: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(Text)
    work_mode: Mapped[str] = mapped_column(String(20))
    role: Mapped[str] = mapped_column(String(30))
    eligible_countries: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stipend_monthly_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    graduation_years: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    is_internship: Mapped[bool] = mapped_column(Boolean)
    synthetic: Mapped[bool] = mapped_column(Boolean)
    url: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    imported_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    search_document: Mapped[object] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', skill_text), 'A') || setweight(to_tsvector('english', description), 'B')",
            persisted=True,
        ),
    )


class DemoUser(Base):
    """Local anonymous identity. A token digest, never the cookie itself, is persisted."""

    __tablename__ = "demo_users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    session_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("demo_users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skills: Mapped[list] = mapped_column(JSONB, nullable=False)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    preferred_roles: Mapped[list] = mapped_column(JSONB, nullable=False)
    preferred_locations: Mapped[list] = mapped_column(JSONB, nullable=False)
    preferred_work_modes: Mapped[list] = mapped_column(JSONB, nullable=False)
    max_duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_stipend_monthly_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hard_constraints: Mapped[dict] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)


class SavedJob(Base):
    __tablename__ = "saved_jobs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("demo_users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    job_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    saved_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)


class JobEmbedding(Base):
    """Versioned local embedding stored in PostgreSQL until pgvector is available."""

    __tablename__ = "job_embeddings"
    __table_args__ = (
        CheckConstraint(
            "jsonb_typeof(embedding) = 'array' AND jsonb_array_length(embedding) = 384",
            name="embedding_384_dimensions",
        ),
    )

    job_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    model_key: Mapped[str] = mapped_column(String(160), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding: Mapped[list] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
