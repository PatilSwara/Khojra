"""Track live-source provenance and conservatively charged API pages."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in (
        ("source_provider", sa.String(30)),
        ("source_id", sa.Text()),
        ("source_id_hash", sa.String(64)),
        ("source_publisher", sa.Text()),
        ("source_country", sa.String(2)),
        ("source_url", sa.Text()),
        ("posted_at", sa.DateTime(timezone=True)),
        ("observed_at", sa.DateTime(timezone=True)),
        ("salary_currency", sa.String(3)),
        ("salary_period", sa.String(20)),
    ):
        op.add_column("jobs", sa.Column(name, kind, nullable=True))
    op.create_index(
        "uq_jobs_provider_source",
        "jobs",
        ["source_provider", "source_id_hash"],
        unique=True,
        postgresql_where=sa.text(
            "source_provider IS NOT NULL AND source_id_hash IS NOT NULL"
        ),
    )
    op.create_index(
        "ix_jobs_source_observed", "jobs", ["source_provider", "observed_at"]
    )
    op.create_table(
        "api_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("plan_key", sa.String(64), nullable=False, unique=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("credits_reserved", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("result_count", sa.Integer(), nullable=True),
        sa.Column("snapshot_path", sa.Text(), nullable=True),
        sa.Column("snapshot_sha256", sa.String(64), nullable=True),
        sa.Column("failure_code", sa.String(60), nullable=True),
        sa.CheckConstraint("credits_reserved = 1", name="one_credit_per_page"),
        sa.CheckConstraint(
            "status IN ('reserved','captured','failed')", name="valid_api_usage_status"
        ),
    )
    op.create_index(
        "ix_api_usage_provider_purpose", "api_usage", ["provider", "purpose"]
    )


def downgrade():
    op.drop_table("api_usage")
    op.drop_index("ix_jobs_source_observed", table_name="jobs")
    op.drop_index("uq_jobs_provider_source", table_name="jobs")
    for name in (
        "salary_period",
        "salary_currency",
        "observed_at",
        "posted_at",
        "source_url",
        "source_country",
        "source_publisher",
        "source_id",
        "source_id_hash",
        "source_provider",
    ):
        op.drop_column("jobs", name)
