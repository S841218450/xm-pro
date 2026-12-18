"""production 简化版：生产计划、农事排产、巡园、用药/施肥记录

依 2026-12-17 简化决策：只保留五类能力；不做通用执行记录、派工/改派留痕、
农事日历与任务提醒。work_record 以 kind 区分 pesticide/fertilizer。

Revision ID: e3b7a5c9d412
Revises: d4e8b2f6a3c1
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e3b7a5c9d412"
down_revision: str | Sequence[str] | None = "d4e8b2f6a3c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "work_plan",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("plot_id", sa.String(32), nullable=False),
        sa.Column("season", sa.String(16), nullable=False),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_work_plan"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_work_plan_farm_id_farm"),
        sa.ForeignKeyConstraint(["plot_id"], ["plot.id"], name="fk_work_plan_plot_id_plot"),
    )
    op.create_index("ix_work_plan_created_at", "work_plan", ["created_at"])
    op.create_index("ix_work_plan_farm_id", "work_plan", ["farm_id"])
    op.create_index("ix_work_plan_plot_id", "work_plan", ["plot_id"])

    op.create_table(
        "work_task",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("plan_id", sa.String(32), nullable=True),
        sa.Column("plot_id", sa.String(32), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("assignee_id", sa.String(32), nullable=True),
        sa.Column("planned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), server_default="planned", nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_work_task"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_work_task_farm_id_farm"),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["work_plan.id"], name="fk_work_task_plan_id_work_plan"
        ),
        sa.ForeignKeyConstraint(["plot_id"], ["plot.id"], name="fk_work_task_plot_id_plot"),
        sa.ForeignKeyConstraint(
            ["assignee_id"], ["employee.id"], name="fk_work_task_assignee_id_employee"
        ),
    )
    op.create_index("ix_work_task_assignee_id", "work_task", ["assignee_id"])
    op.create_index("ix_work_task_created_at", "work_task", ["created_at"])
    op.create_index("ix_work_task_farm_id", "work_task", ["farm_id"])
    op.create_index("ix_work_task_plan_id", "work_task", ["plan_id"])
    op.create_index("ix_work_task_planned_at", "work_task", ["planned_at"])
    op.create_index("ix_work_task_plot_id", "work_task", ["plot_id"])

    op.create_table(
        "scouting_record",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("plot_id", sa.String(32), nullable=False),
        sa.Column("found_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issue_type", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), server_default="low", nullable=False),
        sa.Column("note", sa.String(255), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_scouting_record"),
        sa.ForeignKeyConstraint(
            ["farm_id"], ["farm.id"], name="fk_scouting_record_farm_id_farm"
        ),
        sa.ForeignKeyConstraint(
            ["plot_id"], ["plot.id"], name="fk_scouting_record_plot_id_plot"
        ),
    )
    op.create_index("ix_scouting_record_created_at", "scouting_record", ["created_at"])
    op.create_index("ix_scouting_record_farm_id", "scouting_record", ["farm_id"])
    op.create_index("ix_scouting_record_found_at", "scouting_record", ["found_at"])
    op.create_index("ix_scouting_record_plot_id", "scouting_record", ["plot_id"])

    op.create_table(
        "work_record",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("plot_id", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("material_name", sa.String(128), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("operated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.String(255), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_work_record"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_work_record_farm_id_farm"),
        sa.ForeignKeyConstraint(["plot_id"], ["plot.id"], name="fk_work_record_plot_id_plot"),
    )
    op.create_index("ix_work_record_created_at", "work_record", ["created_at"])
    op.create_index("ix_work_record_farm_id", "work_record", ["farm_id"])
    op.create_index("ix_work_record_operated_at", "work_record", ["operated_at"])
    op.create_index("ix_work_record_plot_id", "work_record", ["plot_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("work_record")
    op.drop_table("scouting_record")
    op.drop_table("work_task")
    op.drop_table("work_plan")
