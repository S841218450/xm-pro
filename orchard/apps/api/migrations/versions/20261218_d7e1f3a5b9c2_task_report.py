"""任务上报：task_report 追加表 + work_task 进度/完成时间 + work_record 任务/效果

Revision ID: d7e1f3a5b9c2
Revises: c4d8e2f6a1b7
Create Date: 2026-12-18

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d7e1f3a5b9c2"
down_revision: str | Sequence[str] | None = "c4d8e2f6a1b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "work_task",
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("work_task", sa.Column("done_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("work_record", sa.Column("task_id", sa.String(32), nullable=True))
    op.add_column("work_record", sa.Column("effect", sa.String(16), nullable=True))
    op.create_index("ix_work_record_task_id", "work_record", ["task_id"])
    op.create_foreign_key(
        "fk_work_record_task_id_work_task",
        "work_record",
        "work_task",
        ["task_id"],
        ["id"],
    )

    op.create_table(
        "task_report",
        sa.Column("farm_id", sa.String(32), nullable=False),
        sa.Column("task_id", sa.String(32), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("effect", sa.String(16), nullable=True),
        sa.Column("effect_note", sa.String(255), nullable=True),
        sa.Column("note", sa.String(255), nullable=True),
        sa.Column("operator_employee_id", sa.String(32), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(16), server_default="manual", nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_task_report"),
        sa.ForeignKeyConstraint(["farm_id"], ["farm.id"], name="fk_task_report_farm_id_farm"),
        sa.ForeignKeyConstraint(
            ["task_id"], ["work_task.id"], name="fk_task_report_task_id_work_task"
        ),
        sa.ForeignKeyConstraint(
            ["operator_employee_id"],
            ["employee.id"],
            name="fk_task_report_operator_employee_id_employee",
        ),
    )
    op.create_index("ix_task_report_created_at", "task_report", ["created_at"])
    op.create_index("ix_task_report_farm_id", "task_report", ["farm_id"])
    op.create_index("ix_task_report_operator_employee_id", "task_report", ["operator_employee_id"])
    op.create_index("ix_task_report_reported_at", "task_report", ["reported_at"])
    op.create_index("ix_task_report_task_id", "task_report", ["task_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("task_report")
    op.drop_constraint("fk_work_record_task_id_work_task", "work_record", type_="foreignkey")
    op.drop_index("ix_work_record_task_id", table_name="work_record")
    op.drop_column("work_record", "effect")
    op.drop_column("work_record", "task_id")
    op.drop_column("work_task", "done_at")
    op.drop_column("work_task", "progress")
