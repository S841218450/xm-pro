"""collect_keyword：page_cursor 改字符串游标 + 新增 pages_fetched

Revision ID: d1a4c8f7b2e6
Revises: c7f2a9d4e6b1
Create Date: 2026-12-31

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d1a4c8f7b2e6"
down_revision: str | Sequence[str] | None = "c7f2a9d4e6b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "collect_keyword",
        "page_cursor",
        existing_type=sa.Integer(),
        type_=sa.String(length=256),
        existing_nullable=False,
        postgresql_using="page_cursor::text",
    )
    op.add_column(
        "collect_keyword",
        sa.Column("pages_fetched", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    # 旧语义：page_cursor = 已抓页数 + 1（起始 1），回填 pages_fetched 保持 max_pages 等价
    op.execute("UPDATE collect_keyword SET pages_fetched = GREATEST(page_cursor::int - 1, 0)")
    op.alter_column("collect_keyword", "pages_fetched", server_default=None)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("UPDATE collect_keyword SET page_cursor = '1' WHERE page_cursor !~ '^[0-9]+$'")
    op.alter_column(
        "collect_keyword",
        "page_cursor",
        existing_type=sa.String(length=256),
        type_=sa.Integer(),
        existing_nullable=False,
        postgresql_using="page_cursor::integer",
    )
    op.drop_column("collect_keyword", "pages_fetched")
