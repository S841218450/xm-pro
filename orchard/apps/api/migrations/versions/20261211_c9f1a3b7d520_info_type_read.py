"""collect_base_item：info_type 与已读标记

政策资讯页需要按类型筛选与"已读/未读"标识；价格走时序表不涉及。

Revision ID: c9f1a3b7d520
Revises: a4c8d2e6f910
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9f1a3b7d520"
down_revision: str | Sequence[str] | None = "a4c8d2e6f910"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "collect_base_item",
        sa.Column("info_type", sa.String(20), nullable=False, server_default="news"),
    )
    op.add_column(
        "collect_base_item",
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_collect_base_item_info_type", "collect_base_item", ["info_type"])
    op.create_index(
        "ix_collect_base_item_type_pub", "collect_base_item", ["info_type", "published_at"]
    )
    # 存量数据回填：政务站群采到的都是政策，其余保持 news
    op.execute(
        """
        UPDATE collect_base_item SET info_type = 'policy'
        WHERE subtask_id IN (
            SELECT id FROM collect_subtask WHERE collector_code = 'gx_gov'
        )
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_collect_base_item_type_pub", table_name="collect_base_item")
    op.drop_index("ix_collect_base_item_info_type", table_name="collect_base_item")
    op.drop_column("collect_base_item", "is_read")
    op.drop_column("collect_base_item", "info_type")
