"""采集监控：执行统计与最近运行（只拼 SQL）。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobRun


async def collect_counts(session: AsyncSession, *, since: datetime) -> dict[str, int]:
    """按状态统计 since 之后的采集 run 数（today/week 共用）。"""
    stmt = (
        select(JobRun.status, func.count(JobRun.id))
        .where(JobRun.type == "collect", JobRun.created_at >= since)
        .group_by(JobRun.status)
    )
    return {status: count for status, count in (await session.execute(stmt)).all()}


async def recent_collect_runs(session: AsyncSession, *, limit: int) -> list[JobRun]:
    """最近若干条采集 run（取每采集器最后状态，不做全表扫描）。"""
    stmt = (
        select(JobRun)
        .where(JobRun.type == "collect")
        .order_by(JobRun.created_at.desc(), JobRun.id.desc())
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
