"""job_run / job_event：PG 表即队列与执行事件

口径见 orchard/docs/决策/2026-12-10-采集链路与PG队列.md：
队列状态、租约、重试与统计都在 job_run 一行内；job_event 记录阶段事件。

Revision ID: 3c7e9a1f2d40
Revises: 9f2c1d7a4b30
Create Date: 2026-12-10

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "3c7e9a1f2d40"
down_revision: str | Sequence[str] | None = "9f2c1d7a4b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "job_run",
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=True),
        sa.Column("scope_key", sa.String(64), nullable=True),
        sa.Column("dedupe_key", sa.String(160), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("worker_id", sa.String(64), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_job_run"),
        sa.UniqueConstraint("dedupe_key", name="uq_job_run_dedupe_key"),
    )
    op.create_index("ix_job_run_type", "job_run", ["type"])
    op.create_index("ix_job_run_status", "job_run", ["status"])
    op.create_index("ix_job_run_scope_key", "job_run", ["scope_key"])
    op.create_index("ix_job_run_run_after", "job_run", ["run_after"])
    op.create_index("ix_job_run_lease_expires_at", "job_run", ["lease_expires_at"])
    op.create_index("ix_job_run_created_at", "job_run", ["created_at"])
    op.create_index("ix_job_run_status_run_after", "job_run", ["status", "run_after"])
    op.create_index("ix_job_run_scope_status", "job_run", ["scope_key", "status"])

    op.create_table(
        "job_event",
        sa.Column("run_id", sa.String(32), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name="fk_job_event_run_id_job_run"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_event"),
    )
    op.create_index("ix_job_event_run_id", "job_event", ["run_id"])
    op.create_index("ix_job_event_run_seq", "job_event", ["run_id", "seq"])
    op.create_index("ix_job_event_created_at", "job_event", ["created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("job_event")
    op.drop_table("job_run")
