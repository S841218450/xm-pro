"""采集工作台聚合查询：窗口内 run 统计、失败轮次与异常事件。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobEvent, JobRun

from ..constants import COLLECT_JOB_TYPES

WINDOW_RUN_LIMIT = 2000
ALERT_EVENT_STAGES = ("blocked", "circuit_open", "empty_result")


async def window_job_stats(
    session: AsyncSession, *, since: datetime
) -> list[tuple[dict[str, Any] | None, str, str | None]]:
    """窗口内采集 run 的 (stats, status, scope_key)，只取聚合需要的列。"""
    stmt = (
        select(JobRun.stats, JobRun.status, JobRun.scope_key)
        .where(JobRun.type.in_(COLLECT_JOB_TYPES), JobRun.created_at >= since)
        .order_by(JobRun.created_at.desc())
        .limit(WINDOW_RUN_LIMIT)
    )
    return [(stats, status, scope) for stats, status, scope in (await session.execute(stmt)).all()]


async def failed_runs_since(
    session: AsyncSession, *, since: datetime, limit: int = 50
) -> list[tuple[str, str | None, str | None, datetime | None]]:
    """窗口内失败终态的 run（id, scope_key, error, finished_at）。"""
    stmt = (
        select(JobRun.id, JobRun.scope_key, JobRun.error, JobRun.finished_at)
        .where(
            JobRun.type.in_(COLLECT_JOB_TYPES),
            JobRun.status == "failed",
            JobRun.created_at >= since,
        )
        .order_by(JobRun.created_at.desc(), JobRun.id.desc())
        .limit(limit)
    )
    return [(row[0], row[1], row[2], row[3]) for row in (await session.execute(stmt)).all()]


async def alert_events_since(
    session: AsyncSession, *, since: datetime, limit: int = 50
) -> list[tuple[str, str, str, str | None, datetime]]:
    """窗口内的异常阶段事件（run_id, stage, message, scope_key, created_at）。"""
    stmt = (
        select(
            JobEvent.run_id,
            JobEvent.stage,
            JobEvent.message,
            JobRun.scope_key,
            JobEvent.created_at,
        )
        .join(JobRun, JobRun.id == JobEvent.run_id)
        .where(
            JobRun.type.in_(COLLECT_JOB_TYPES),
            JobEvent.stage.in_(ALERT_EVENT_STAGES),
            JobEvent.created_at >= since,
        )
        .order_by(JobEvent.created_at.desc(), JobEvent.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).all())
