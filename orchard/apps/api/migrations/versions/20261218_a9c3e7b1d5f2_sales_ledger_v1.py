"""销售台账 V1 最小 + work_record 金额字段（现金流水制）

依家庭经营定位决策 §5（2026-12-17）：收入台账最小后端进 V1（记一笔/列表/
已收未收），赚赔只算已收；work_record 增加选填金额字段进支出聚合。
更正走「作废 + 重开」随 M1 批次补，V1 仅可翻转已收/未收。

Revision ID: a9c3e7b1d5f2
Revises: f6a9b4c2d8e1
Create Date: 2026-12-18

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a9c3e7b1d5f2"
down_revision: str | Sequence[str] | None = "f6a9b4c2d8e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "sales_order",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "paid", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("customer_id", sa.String(32), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_sales_order"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_sales_order_farm_id_farm"),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customer.id"], name="fk_sales_order_customer_id_customer"
        ),
    )
    op.create_index("ix_sales_order_farm_id", "sales_order", ["farm_id"])
    op.create_index("ix_sales_order_occurred_at", "sales_order", ["occurred_at"])
    op.create_index("ix_sales_order_created_at", "sales_order", ["created_at"])
    op.create_index("ix_sales_order_customer_id", "sales_order", ["customer_id"])
    op.add_column(
        "work_record", sa.Column("amount", sa.Numeric(12, 2), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("work_record", "amount")
    op.drop_index("ix_sales_order_customer_id", table_name="sales_order")
    op.drop_index("ix_sales_order_created_at", table_name="sales_order")
    op.drop_index("ix_sales_order_occurred_at", table_name="sales_order")
    op.drop_index("ix_sales_order_farm_id", table_name="sales_order")
    op.drop_table("sales_order")
