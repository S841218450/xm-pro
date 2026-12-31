"""C9 增量时间窗：库内最新记录时间 → 上次有产出 run 完成时刻 → recent_days 回退，再减 overlap。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobRun

from ..constants import COLLECT_JOB_TYPES
from ..models import CollectBaseItem, CollectSubtask

OVERLAP_HOURS = 24
RECENT_DAYS = 30


def in_window(published_at: datetime | None, cutoff: datetime) -> bool:
    """发布时间不早于 cutoff 才收（无发布时间的条目不过滤）。"""
    if published_at is None:
        return True
    value = published_at if published_at.tzinfo else published_at.replace(tzinfo=UTC)
    return value >= cutoff


async def latest_record_time(session: AsyncSession, subtask_id: str) -> datetime | None:
    """库内该子任务最新的发布时间（第一级）。"""
    return await session.scalar(
        select(func.max(CollectBaseItem.published_at)).where(
            CollectBaseItem.subtask_id == subtask_id
        )
    )


async def last_productive_run_time(
    session: AsyncSession, subtask: CollectSubtask
) -> datetime | None:
    """该子任务最近一次有产出的 run 的完成时刻（第二级）。"""
    stmt = (
        select(JobRun.stats, JobRun.finished_at)
        .where(
            JobRun.type.in_(COLLECT_JOB_TYPES),
            JobRun.payload["subtask_id"].as_string() == subtask.id,
            JobRun.finished_at.is_not(None),
        )
        .order_by(JobRun.finished_at.desc())
        .limit(50)
    )
    rows = (await session.execute(stmt)).all()
    for stats, finished_at in rows:
        if (
            isinstance(stats, dict)
            and int(stats.get("new") or 0) > 0
            and isinstance(finished_at, datetime)
        ):
            return finished_at
    return None


async def resolve_cutoff(
    session: AsyncSession,
    subtask: CollectSubtask,
    *,
    now: datetime | None = None,
    recent_days: int = RECENT_DAYS,
    overlap_hours: int = OVERLAP_HOURS,
) -> datetime:
    """三级回退取基准时间，再减去 overlap（默认 24h）得到过滤下限。"""
    base = await latest_record_time(session, subtask.id)
    if base is None:
        base = await last_productive_run_time(session, subtask)
    if base is None:
        base = (now or datetime.now(UTC)) - timedelta(days=recent_days)
    if base.tzinfo is None:
        base = base.replace(tzinfo=UTC)
    return base - timedelta(hours=overlap_hours)
