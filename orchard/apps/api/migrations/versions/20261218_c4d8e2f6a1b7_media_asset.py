"""公共媒体资产 media_asset（本地卷 / COS 私有桶，temp→bound）

Revision ID: c4d8e2f6a1b7
Revises: a9c3e7b1d5f2
Create Date: 2026-12-18

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4d8e2f6a1b7"
down_revision: str | Sequence[str] | None = "a9c3e7b1d5f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "media_asset",
        sa.Column("farm_id", sa.String(32), nullable=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("storage", sa.String(16), nullable=False),
        sa.Column("object_key", sa.String(512), nullable=False),
        sa.Column("url", sa.String(1024), nullable=True),
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploaded_by", sa.String(32), nullable=True),
        sa.Column("ref_type", sa.String(32), nullable=True),
        sa.Column("ref_id", sa.String(32), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_media_asset"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_media_asset_farm_id_farm"),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["sys_user.id"], name="fk_media_asset_uploaded_by_sys_user"
        ),
    )
    op.create_index("ix_media_asset_created_at", "media_asset", ["created_at"])
    op.create_index("ix_media_asset_expires_at", "media_asset", ["expires_at"])
    op.create_index("ix_media_asset_farm_id", "media_asset", ["farm_id"])
    op.create_index("ix_media_asset_hash", "media_asset", ["hash"])
    op.create_index("ix_media_asset_kind", "media_asset", ["kind"])
    op.create_index("ix_media_asset_ref_id", "media_asset", ["ref_id"])
    op.create_index("ix_media_asset_ref_type", "media_asset", ["ref_type"])
    op.create_index("ix_media_asset_status", "media_asset", ["status"])
    op.create_index("ix_media_asset_uploaded_by", "media_asset", ["uploaded_by"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("media_asset")
