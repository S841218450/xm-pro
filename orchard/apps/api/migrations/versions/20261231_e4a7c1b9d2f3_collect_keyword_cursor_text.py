"""collect_keyword.page_cursor 改 TEXT：评论游标状态可含待抓子楼队列

Revision ID: e4a7c1b9d2f3
Revises: d1a4c8f7b2e6
Create Date: 2026-12-31

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4a7c1b9d2f3"
down_revision: str | Sequence[str] | None = "d1a4c8f7b2e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "collect_keyword",
        "page_cursor",
        existing_type=sa.String(length=256),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "collect_keyword",
        "page_cursor",
        existing_type=sa.Text(),
        type_=sa.String(length=256),
        existing_nullable=False,
        postgresql_using="left(page_cursor, 256)",
    )
