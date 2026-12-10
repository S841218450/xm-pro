"""created_at 建索引（列表默认按时间倒序）

背景：列表查询统一 `order_by(created_at desc, id desc)`，created_at 无索引会导致
排序走全表扫。数据库规范 §5.1 要求排序/过滤列有索引（守门规则 DB-008）。

Revision ID: 9f2c1d7a4b30
Revises: 5520f473c49e
Create Date: 2026-12-10

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9f2c1d7a4b30"
down_revision: str | Sequence[str] | None = "5520f473c49e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 所有使用 IdTimestampMixin 的表
TABLES: tuple[str, ...] = ("role", "sys_user", "farm", "plot", "crop_variety")


def upgrade() -> None:
    """Upgrade schema."""
    for table in TABLES:
        op.create_index(f"ix_{table}_created_at", table, ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    for table in TABLES:
        op.drop_index(f"ix_{table}_created_at", table_name=table)
