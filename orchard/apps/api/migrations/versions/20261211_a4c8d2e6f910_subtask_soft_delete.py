"""collect_subtask 软删：改为 deleted_at + 部分唯一索引

原因：子任务存在执行历史（collect_keyword.subtask_id 外键）时，改计划配置不能硬删；
改为「旧行软删 + 新行插入」。唯一约束 (plan_id, collector_code) 收敛为部分索引，
只约束未删除的行。

Revision ID: a4c8d2e6f910
Revises: 7b2e5c9d1a30
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a4c8d2e6f910"
down_revision: str | Sequence[str] | None = "7b2e5c9d1a30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "collect_subtask",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(
        "uq_collect_subtask_plan_collector", "collect_subtask", type_="unique"
    )
    op.create_index(
        "uq_collect_subtask_plan_collector",
        "collect_subtask",
        ["plan_id", "collector_code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("uq_collect_subtask_plan_collector", table_name="collect_subtask")
    op.create_unique_constraint(
        "uq_collect_subtask_plan_collector",
        "collect_subtask",
        ["plan_id", "collector_code"],
    )
    op.drop_column("collect_subtask", "deleted_at")
