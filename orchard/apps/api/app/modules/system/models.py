"""系统模块 ORM：任务队列、执行事件与文件资产（PG 表即队列，见采集链路决策 D14）。

- `job_run` 既是队列行也是执行事实：状态、租约、重试、统计都在一行里；
- `job_event` 是链路追踪：一次执行（trace_id = job_run.id）按阶段追加事件；
- `file_asset` 是文件资产（采集失败快照等），本地卷存储、路径相对 asset_dir；
- 三张表通用（采集/日报/推送共用），采集语义靠 `type` 与 `payload` 区分。
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

# PG 上 JSONB，SQLite 测试退化为 JSON（与 masterdata 模块同策略）
JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")

# 队列状态（varchar 短码，不用 PG enum；值域校验在应用层）
JOB_PENDING = "pending"
JOB_RUNNING = "running"
JOB_SUCCEEDED = "succeeded"
JOB_FAILED = "failed"
JOB_CANCELED = "canceled"
JOB_PARTIAL_FAILED = "partial_failed"


class JobRun(Base, IdTimestampMixin):
    """队列行 + 执行事实。

    `scope_key` 是串行键（采集时 = 平台 code）：同一 scope_key 同时只允许
    一个 running 行，用来保证「平台内并发固定 1」。
    """

    __tablename__ = "job_run"
    __snowflake_module__ = SnowflakeModule.JOB_RUN

    type: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(20), default=JOB_PENDING, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, default=dict)
    stats: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)

    scope_key: Mapped[str | None] = mapped_column(String(64), index=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(160))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    worker_id: Mapped[str | None] = mapped_column(String(64))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_job_run_dedupe_key"),
        Index("ix_job_run_status_run_after", "status", "run_after"),
        Index("ix_job_run_scope_status", "scope_key", "status"),
    )


class JobEvent(Base, IdTimestampMixin):
    """执行事件：按 seq 递增，供前端渲染时间线与排查。"""

    __tablename__ = "job_event"
    __snowflake_module__ = SnowflakeModule.JOB_EVENT

    run_id: Mapped[str] = mapped_column(ForeignKey("job_run.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(32))
    level: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)

    __table_args__ = (Index("ix_job_event_run_seq", "run_id", "seq"),)


class FileAsset(Base, IdTimestampMixin):
    """文件资产：失败快照等；`path` 相对设置项 `asset_dir`，删文件与删行由清理任务成对执行。"""

    __tablename__ = "file_asset"
    __snowflake_module__ = SnowflakeModule.FILE_ASSET

    kind: Mapped[str] = mapped_column(String(32), index=True)
    path: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(64), default="text/html")
    size_bytes: Mapped[int] = mapped_column(Integer)
    ref_type: Mapped[str | None] = mapped_column(String(32), index=True)
    ref_id: Mapped[str | None] = mapped_column(String(32), index=True)
    meta: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)
