"""employee / customer：M1 主数据补齐（员工/临时工、客户档案）

员工服务农事任务派工与执行记录，客户供销售台账引用；均为主数据软删。

Revision ID: d4e8b2f6a3c1
Revises: b7d3e9f2a145
Create Date: 2026-12-15

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e8b2f6a3c1"
down_revision: str | Sequence[str] | None = "b7d3e9f2a145"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "employee",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("role", sa.String(32), nullable=True),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_employee"),
    )
    op.create_index("ix_employee_created_at", "employee", ["created_at"])
    op.create_index("ix_employee_deleted_at", "employee", ["deleted_at"])
    op.create_index("ix_employee_name", "employee", ["name"])

    op.create_table(
        "customer",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("type", sa.String(16), server_default="individual", nullable=False),
        sa.Column("level", sa.String(16), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_customer"),
    )
    op.create_index("ix_customer_created_at", "customer", ["created_at"])
    op.create_index("ix_customer_deleted_at", "customer", ["deleted_at"])
    op.create_index("ix_customer_name", "customer", ["name"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("customer")
    op.drop_table("employee")
