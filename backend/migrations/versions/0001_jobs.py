"""Initial offline search corpus."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(80), primary_key=True),
        *[
            sa.Column(n, sa.Text(), nullable=False)
            for n in (
                "title",
                "company",
                "description",
                "skill_text",
                "location",
                "url",
            )
        ],
        sa.Column("skills", postgresql.JSONB(), nullable=False),
        sa.Column("work_mode", sa.String(20), nullable=False),
        sa.Column("role", sa.String(30), nullable=False),
        sa.Column("eligible_countries", postgresql.JSONB(), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("stipend_monthly_inr", sa.Integer(), nullable=True),
        sa.Column("graduation_years", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("is_internship", sa.Boolean(), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "search_document",
            postgresql.TSVECTOR(),
            sa.Computed(
                "setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', skill_text), 'A') || setweight(to_tsvector('english', description), 'B')",
                persisted=True,
            ),
        ),
        sa.CheckConstraint(
            "duration_months IS NULL OR duration_months > 0", name="positive_duration"
        ),
        sa.CheckConstraint(
            "stipend_monthly_inr IS NULL OR stipend_monthly_inr >= 0",
            name="nonnegative_stipend",
        ),
        sa.CheckConstraint(
            "status IN ('active','closed','unknown','stale')", name="valid_status"
        ),
        sa.CheckConstraint(
            "work_mode IN ('onsite','remote','hybrid','unknown')",
            name="valid_work_mode",
        )
    )
    op.create_index(
        "ix_jobs_search", "jobs", ["search_document"], postgresql_using="gin"
    )
    op.create_index("ix_jobs_filters", "jobs", ["status", "is_internship", "location"])


def downgrade():
    op.drop_table("jobs")
