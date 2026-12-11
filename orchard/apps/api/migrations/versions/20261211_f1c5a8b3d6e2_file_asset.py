"""file_asset：采集失败快照等文件资产（本地卷）

失败页面片段先落盘、行里只存相对路径与元数据；清理任务按保留期成对删除文件与行。

Revision ID: f1c5a8b3d6e2
Revises: d8e4b1c2a9f7
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f1c5a8b3d6e2"
down_revision: str | Sequence[str] | None = "d8e4b1c2a9f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "file_asset",
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("path", sa.String(512), nullable=False),
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("ref_type", sa.String(32), nullable=True),
        sa.Column("ref_id", sa.String(32), nullable=True),
        sa.Column("meta", postgresql.JSONB(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_file_asset"),
    )
    op.create_index("ix_file_asset_kind", "file_asset", ["kind"])
    op.create_index("ix_file_asset_ref_type", "file_asset", ["ref_type"])
    op.create_index("ix_file_asset_ref_id", "file_asset", ["ref_id"])
    op.create_index("ix_file_asset_created_at", "file_asset", ["created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_file_asset_created_at", table_name="file_asset")
    op.drop_index("ix_file_asset_ref_id", table_name="file_asset")
    op.drop_index("ix_file_asset_ref_type", table_name="file_asset")
    op.drop_index("ix_file_asset_kind", table_name="file_asset")
    op.drop_table("file_asset")
