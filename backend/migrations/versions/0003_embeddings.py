"""Store fixed-size local embeddings for exact search over the fixture corpus."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "job_embeddings",
        sa.Column(
            "job_id",
            sa.String(80),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("model_key", sa.String(160), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("embedding", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(embedding) = 'array' AND jsonb_array_length(embedding) = 384",
            name="embedding_384_dimensions",
        ),
    )
    op.create_index("ix_job_embeddings_model", "job_embeddings", ["model_key"])


def downgrade():
    op.drop_table("job_embeddings")
