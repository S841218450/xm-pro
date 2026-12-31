"""collect_setting：登录态待人工处理（blocked_login hold，持久不随 TTL 过期）

Revision ID: c7f2a9d4e6b1
Revises: b3e8d1a6c402
Create Date: 2026-12-31

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c7f2a9d4e6b1"
down_revision: str | Sequence[str] | None = "b3e8d1a6c402"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "collect_setting",
        sa.Column(
            "login_holds",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("collect_setting", "login_holds")
