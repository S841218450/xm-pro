"""采集计划意图结构化：collect_plan 加 target_kind / target_intent

Revision ID: b3e8d1a6c402
Revises: d7e1f3a5b9c2
Create Date: 2026-12-26

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b3e8d1a6c402"
down_revision: str | Sequence[str] | None = "d7e1f3a5b9c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("collect_plan", sa.Column("target_kind", sa.String(32), nullable=True))
    op.add_column(
        "collect_plan", sa.Column("target_intent", postgresql.JSONB(), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("collect_plan", "target_intent")
    op.drop_column("collect_plan", "target_kind")
