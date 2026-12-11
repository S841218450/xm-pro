"""collect_setting：采集总开关与采集器级开关（单行配置）

采集监控页「一键关停并回退人工录入」需要持久化开关；调度与 worker 在执行前
读取该行。空表语义为默认全开（不在读取时写库）。

Revision ID: d8e4b1c2a9f7
Revises: c9f1a3b7d520
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d8e4b1c2a9f7"
down_revision: str | Sequence[str] | None = "c9f1a3b7d520"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "collect_setting",
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("disabled_collectors", postgresql.JSONB(), nullable=False),
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_setting"),
    )
    op.create_index("ix_collect_setting_created_at", "collect_setting", ["created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_collect_setting_created_at", table_name="collect_setting")
    op.drop_table("collect_setting")
