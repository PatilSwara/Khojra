from sqlalchemy import Boolean, Computed, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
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
