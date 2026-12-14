"""goods_price_snapshot 加 category：产地价与农资价分区

口径（调研 2026-12-11 §4.1）：价格加 `category`（produce/fertilizer/pesticide/index），
否则化肥均价与产地挂牌价会混进同一条趋势线。唯一键同步扩为
(source, category, region, variety, sample_at)。

历史行一律按 `produce` 回填：加列前只会存在产地价（惠农网/人工）。

Revision ID: b7d3e9f2a145
Revises: f1c5a8b3d6e2
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7d3e9f2a145"
down_revision: str | Sequence[str] | None = "f1c5a8b3d6e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "goods_price_snapshot",
        sa.Column("category", sa.String(16), nullable=False, server_default="produce"),
    )
    op.drop_constraint(
        "uq_price_source_region_variety_at", "goods_price_snapshot", type_="unique"
    )
    op.create_unique_constraint(
        "uq_price_source_cat_region_variety_at",
        "goods_price_snapshot",
        ["source", "category", "region", "variety", "sample_at"],
    )
    op.create_index(
        "ix_goods_price_snapshot_category", "goods_price_snapshot", ["category"]
    )
    op.create_index(
        "ix_price_category_sample_at", "goods_price_snapshot", ["category", "sample_at"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_price_category_sample_at", table_name="goods_price_snapshot")
    op.drop_index("ix_goods_price_snapshot_category", table_name="goods_price_snapshot")
    op.drop_constraint(
        "uq_price_source_cat_region_variety_at", "goods_price_snapshot", type_="unique"
    )
    op.create_unique_constraint(
        "uq_price_source_region_variety_at",
        "goods_price_snapshot",
        ["source", "region", "variety", "sample_at"],
    )
    op.drop_column("goods_price_snapshot", "category")
