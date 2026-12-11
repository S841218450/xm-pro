"""goods_price_snapshot：产地行情价格时序（价格不做内容去重）

口径：唯一键 (source, region, variety, sample_at) 保证同一采样幂等，
不同时刻全部保留；趋势由查询聚合。

Revision ID: 7b2e5c9d1a30
Revises: 5a1d8b2c6e70
Create Date: 2026-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7b2e5c9d1a30"
down_revision: str | Sequence[str] | None = "5a1d8b2c6e70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "goods_price_snapshot",
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("variety", sa.String(64), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("sample_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("raw", postgresql.JSONB(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_goods_price_snapshot"),
        sa.UniqueConstraint(
            "source",
            "region",
            "variety",
            "sample_at",
            name="uq_price_source_region_variety_at",
        ),
    )
    op.create_index("ix_goods_price_snapshot_source", "goods_price_snapshot", ["source"])
    op.create_index("ix_goods_price_snapshot_sample_at", "goods_price_snapshot", ["sample_at"])
    op.create_index(
        "ix_price_variety_sample_at", "goods_price_snapshot", ["variety", "sample_at"]
    )
    op.create_index(
        "ix_goods_price_snapshot_created_at", "goods_price_snapshot", ["created_at"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("goods_price_snapshot")
