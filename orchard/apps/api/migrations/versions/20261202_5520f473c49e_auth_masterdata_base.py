"""auth 与 masterdata 初始表

role / sys_user / farm / plot / crop_variety 五张表；
约束与索引命名按 app/db/base.py 的 NAMING_CONVENTION；
JSONB 仅 PostgreSQL 生效（permissions、boundary_geojson）。

Revision ID: 5520f473c49e
Revises:
Create Date: 2026-12-02 14:28:58.046513

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "5520f473c49e"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "role",
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("permissions", postgresql.JSONB(), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("remark", sa.String(255), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_role"),
        sa.UniqueConstraint("code", name="uq_role_code"),
    )

    op.create_table(
        "sys_user",
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(128), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("employee_id", sa.String(32), nullable=True),
        sa.Column("role_id", sa.String(32), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_sys_user"),
        sa.UniqueConstraint("username", name="uq_sys_user_username"),
        sa.ForeignKeyConstraint(["role_id"], ["role.id"], name="fk_sys_user_role_id_role"),
    )
    op.create_index("ix_sys_user_role_id", "sys_user", ["role_id"])

    op.create_table(
        "farm",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("area_mu", sa.Numeric(10, 2), nullable=True),
        sa.Column("address", sa.String(255), nullable=True),
        sa.Column("contact", sa.String(64), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_farm"),
    )
    op.create_index("ix_farm_deleted_at", "farm", ["deleted_at"])
    op.create_index("ix_farm_name", "farm", ["name"])

    op.create_table(
        "plot",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("area_mu", sa.Numeric(10, 2), nullable=True),
        sa.Column("boundary_geojson", postgresql.JSONB(), nullable=True),
        sa.Column("soil_type", sa.String(32), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_plot"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_plot_farm_id_farm"),
    )
    op.create_index("ix_plot_deleted_at", "plot", ["deleted_at"])
    op.create_index("ix_plot_farm_id", "plot", ["farm_id"])
    op.create_index("ix_plot_name", "plot", ["name"])

    op.create_table(
        "crop_variety",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("category", sa.String(32), nullable=True),
        sa.Column("maturity_days", sa.Integer(), nullable=True),
        sa.Column("remark", sa.String(255), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_crop_variety"),
    )
    op.create_index("ix_crop_variety_deleted_at", "crop_variety", ["deleted_at"])
    op.create_index("ix_crop_variety_name", "crop_variety", ["name"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("plot")
    op.drop_table("crop_variety")
    op.drop_table("farm")
    op.drop_table("sys_user")
    op.drop_table("role")
