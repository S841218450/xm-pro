"""采集监控：执行统计与最近运行（只拼 SQL）。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobRun

from ..constants import COLLECT_JOB_TYPES


async def collect_counts(session: AsyncSession, *, since: datetime) -> dict[str, int]:
    """按状态统计 since 之后的采集 run 数（today/week 共用）。"""
    stmt = (
        select(JobRun.status, func.count(JobRun.id))
        .where(JobRun.type.in_(COLLECT_JOB_TYPES), JobRun.created_at >= since)
        .group_by(JobRun.status)
    )
    return {status: count for status, count in (await session.execute(stmt)).all()}


async def recent_collect_status(
    session: AsyncSession, *, limit: int
) -> list[tuple[str | None, str, datetime]]:
    """最近若干条采集 run 的 (scope_key, status, created_at)，只取需要的列。"""
    stmt = (
        select(JobRun.scope_key, JobRun.status, JobRun.created_at)
        .where(JobRun.type.in_(COLLECT_JOB_TYPES))
        .order_by(JobRun.created_at.desc(), JobRun.id.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).all())
