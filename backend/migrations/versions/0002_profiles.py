"""Anonymous local profiles and saved opportunities."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "demo_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "user_profiles",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("demo_users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("skills", postgresql.JSONB(), nullable=False),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("preferred_roles", postgresql.JSONB(), nullable=False),
        sa.Column("preferred_locations", postgresql.JSONB(), nullable=False),
        sa.Column("preferred_work_modes", postgresql.JSONB(), nullable=False),
        sa.Column("max_duration_months", sa.Integer(), nullable=True),
        sa.Column("min_stipend_monthly_inr", sa.Integer(), nullable=True),
        sa.Column("hard_constraints", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 2020 AND 2040",
            name="valid_graduation_year",
        ),
        sa.CheckConstraint(
            "max_duration_months IS NULL OR max_duration_months BETWEEN 1 AND 24",
            name="valid_max_duration",
        ),
        sa.CheckConstraint(
            "min_stipend_monthly_inr IS NULL OR min_stipend_monthly_inr >= 0",
            name="valid_min_stipend",
        ),
        sa.CheckConstraint("char_length(country_code) = 2", name="two_letter_country"),
    )
    op.create_table(
        "saved_jobs",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("demo_users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "job_id",
            sa.String(80),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_saved_jobs_recent", "saved_jobs", ["user_id", "saved_at"])


def downgrade():
    op.drop_table("saved_jobs")
    op.drop_table("user_profiles")
    op.drop_table("demo_users")
