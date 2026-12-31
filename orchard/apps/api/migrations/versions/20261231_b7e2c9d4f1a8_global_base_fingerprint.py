"""collect_base_item 指纹改为全局唯一（跨任务防重）

Revision ID: b7e2c9d4f1a8
Revises: f3c1a9d7e5b2
Create Date: 2026-12-31

"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7e2c9d4f1a8"
down_revision: str | Sequence[str] | None = "f3c1a9d7e5b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema：先清理同指纹历史重复行（保留最早 id），再换全局唯一约束。"""
    op.drop_constraint("uq_collect_base_item_sub_fp", "collect_base_item", type_="unique")
    op.execute(
        "DELETE FROM collect_base_item WHERE id NOT IN "
        "(SELECT MIN(id) FROM collect_base_item GROUP BY fingerprint)"
    )
    op.create_unique_constraint(
        "uq_collect_base_item_fingerprint", "collect_base_item", ["fingerprint"]
    )


def downgrade() -> None:
    """Downgrade schema（不恢复已清理的重复行）。"""
    op.drop_constraint(
        "uq_collect_base_item_fingerprint", "collect_base_item", type_="unique"
    )
    op.create_unique_constraint(
        "uq_collect_base_item_sub_fp", "collect_base_item", ["subtask_id", "fingerprint"]
    )
