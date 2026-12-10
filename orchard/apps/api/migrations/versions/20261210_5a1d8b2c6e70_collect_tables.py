"""collect_*：采集计划、子任务、关键词、原始行、基底、过滤规则

口径见 orchard/docs/决策/2026-12-10-采集链路与PG队列.md。run 由 job_run 承载，
本迁移不建 run 表。

Revision ID: 5a1d8b2c6e70
Revises: 3c7e9a1f2d40
Create Date: 2026-12-10

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "5a1d8b2c6e70"
down_revision: str | Sequence[str] | None = "3c7e9a1f2d40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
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
    ]


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "collect_plan",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("interval_seconds", sa.Integer(), nullable=False),
        sa.Column("retry_cap", sa.Integer(), nullable=False),
        sa.Column("window_from", sa.String(5), nullable=False),
        sa.Column("window_to", sa.String(5), nullable=False),
        sa.Column("skip_probability", sa.Integer(), nullable=False),
        sa.Column("filter_rule_id", sa.String(32), nullable=True),
        sa.Column("remark", sa.String(255), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_collect_plan"),
    )
    op.create_index("ix_collect_plan_name", "collect_plan", ["name"])
    op.create_index("ix_collect_plan_created_at", "collect_plan", ["created_at"])

    op.create_table(
        "collect_subtask",
        sa.Column("plan_id", sa.String(32), nullable=False),
        sa.Column("collector_code", sa.String(32), nullable=False),
        sa.Column("collector_type", sa.String(20), nullable=False),
        sa.Column("risk_level", sa.String(10), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("keywords", postgresql.JSONB(), nullable=False),
        sa.Column("params", postgresql.JSONB(), nullable=False),
        sa.Column("fields", postgresql.JSONB(), nullable=False),
        sa.Column("spec_version", sa.String(16), nullable=False),
        sa.Column("risk_override", postgresql.JSONB(), nullable=True),
        sa.Column("page_size", sa.Integer(), nullable=False),
        sa.Column("max_pages_per_keyword", sa.Integer(), nullable=False),
        sa.Column("stop_on_repeat_ratio", sa.Integer(), nullable=False),
        sa.Column("daily_item_cap", sa.Integer(), nullable=False),
        sa.Column("watermark_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("watermark_to", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["collect_plan.id"], name="fk_collect_subtask_plan_id_collect_plan"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_subtask"),
        sa.UniqueConstraint(
            "plan_id", "collector_code", name="uq_collect_subtask_plan_collector"
        ),
    )
    op.create_index("ix_collect_subtask_plan_id", "collect_subtask", ["plan_id"])
    op.create_index("ix_collect_subtask_collector_code", "collect_subtask", ["collector_code"])
    op.create_index("ix_collect_subtask_created_at", "collect_subtask", ["created_at"])

    op.create_table(
        "collect_keyword",
        sa.Column("run_id", sa.String(32), nullable=False),
        sa.Column("subtask_id", sa.String(32), nullable=False),
        sa.Column("keyword", sa.String(64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("page_cursor", sa.Integer(), nullable=False),
        sa.Column("fetched_count", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name="fk_collect_keyword_run_id_job_run"
        ),
        sa.ForeignKeyConstraint(
            ["subtask_id"],
            ["collect_subtask.id"],
            name="fk_collect_keyword_subtask_id_collect_subtask",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_keyword"),
    )
    op.create_index("ix_collect_keyword_run_id", "collect_keyword", ["run_id"])
    op.create_index("ix_collect_keyword_subtask_id", "collect_keyword", ["subtask_id"])
    op.create_index("ix_collect_keyword_run_seq", "collect_keyword", ["run_id", "seq"])
    op.create_index("ix_collect_keyword_created_at", "collect_keyword", ["created_at"])

    op.create_table(
        "collect_raw_item",
        sa.Column("run_id", sa.String(32), nullable=False),
        sa.Column("keyword_id", sa.String(32), nullable=True),
        sa.Column("subtask_id", sa.String(32), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("fingerprint_algo", sa.String(32), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("filtered_by", sa.String(64), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name="fk_collect_raw_item_run_id_job_run"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_collect_raw_item"),
    )
    op.create_index("ix_collect_raw_item_run_id", "collect_raw_item", ["run_id"])
    op.create_index("ix_collect_raw_item_subtask_id", "collect_raw_item", ["subtask_id"])
    op.create_index("ix_collect_raw_item_keyword_id", "collect_raw_item", ["keyword_id"])
    op.create_index("ix_collect_raw_item_fingerprint", "collect_raw_item", ["fingerprint"])
    op.create_index("ix_collect_raw_item_fetched_at", "collect_raw_item", ["fetched_at"])
    op.create_index(
        "ix_collect_raw_item_sub_fp", "collect_raw_item", ["subtask_id", "fingerprint"]
    )
    op.create_index("ix_collect_raw_item_created_at", "collect_raw_item", ["created_at"])

    op.create_table(
        "collect_base_item",
        sa.Column("subtask_id", sa.String(32), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("author", sa.String(128), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_collect_base_item"),
        sa.UniqueConstraint(
            "subtask_id", "fingerprint", name="uq_collect_base_item_sub_fp"
        ),
    )
    op.create_index("ix_collect_base_item_subtask_id", "collect_base_item", ["subtask_id"])
    op.create_index("ix_collect_base_item_fingerprint", "collect_base_item", ["fingerprint"])
    op.create_index("ix_collect_base_item_published_at", "collect_base_item", ["published_at"])
    op.create_index("ix_collect_base_item_created_at", "collect_base_item", ["created_at"])

    op.create_table(
        "collect_filter_rule",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("rule_code", sa.String(32), nullable=False),
        sa.Column("params", postgresql.JSONB(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_collect_filter_rule"),
    )
    op.create_index("ix_collect_filter_rule_rule_code", "collect_filter_rule", ["rule_code"])
    op.create_index("ix_collect_filter_rule_created_at", "collect_filter_rule", ["created_at"])


def downgrade() -> None:
    """Downgrade schema."""
    for table in (
        "collect_filter_rule",
        "collect_base_item",
        "collect_raw_item",
        "collect_keyword",
        "collect_subtask",
        "collect_plan",
    ):
        op.drop_table(table)
