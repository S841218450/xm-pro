"""collect_base_item 增最小转写字段（占位/成功/失败态）

Revision ID: f3c1a9d7e5b2
Revises: e4a7c1b9d2f3
Create Date: 2026-12-31

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f3c1a9d7e5b2"
down_revision: str | Sequence[str] | None = "e4a7c1b9d2f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "collect_base_item",
        sa.Column(
            "transcript_state",
            sa.String(length=16),
            server_default="not_applicable",
            nullable=False,
        ),
    )
    op.add_column(
        "collect_base_item", sa.Column("transcript_source", sa.String(length=16), nullable=True)
    )
    op.add_column(
        "collect_base_item", sa.Column("transcript_model", sa.String(length=64), nullable=True)
    )
    op.add_column("collect_base_item", sa.Column("transcript_text", sa.Text(), nullable=True))
    op.add_column(
        "collect_base_item",
        sa.Column("transcript_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_collect_base_item_transcript_state"),
        "collect_base_item",
        ["transcript_state"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_collect_base_item_transcript_state"), table_name="collect_base_item")
    op.drop_column("collect_base_item", "transcript_at")
    op.drop_column("collect_base_item", "transcript_text")
    op.drop_column("collect_base_item", "transcript_model")
    op.drop_column("collect_base_item", "transcript_source")
    op.drop_column("collect_base_item", "transcript_state")
