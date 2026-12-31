"""转写片级缓存 / 用量流水（ASR 二期）

Revision ID: e6b2a8d4c1f3
Revises: b7e2c9d4f1a8
Create Date: 2026-12-31

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e6b2a8d4c1f3"
down_revision: str | Sequence[str] | None = "b7e2c9d4f1a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "collect_transcript_chunk",
        sa.Column("audio_sha256", sa.String(length=64), nullable=False),
        sa.Column("engine", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("chunk_seconds", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("source_item_id", sa.String(length=64), nullable=False),
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_transcript_chunk"),
        sa.UniqueConstraint(
            "audio_sha256", "engine", name="uq_collect_transcript_chunk_audio_engine"
        ),
    )
    op.create_index(
        "ix_collect_transcript_chunk_created_at", "collect_transcript_chunk", ["created_at"]
    )
    op.create_table(
        "collect_transcript_usage",
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=64), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_transcript_usage"),
    )
    op.create_index(
        "ix_collect_transcript_usage_created_at", "collect_transcript_usage", ["created_at"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_collect_transcript_usage_created_at", table_name="collect_transcript_usage")
    op.drop_table("collect_transcript_usage")
    op.drop_index(
        "ix_collect_transcript_chunk_created_at", table_name="collect_transcript_chunk"
    )
    op.drop_table("collect_transcript_chunk")
