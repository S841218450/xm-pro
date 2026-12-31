"""执行记录与事件：列表、详情、批量状态、时间线。"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobEvent, JobRun

from ..constants import COLLECT_JOB_TYPES
from ..models import CollectSubtask


async def list_runs(
    session: AsyncSession,
    *,
    plan_id: str | None,
    status: str | None,
    limit: int,
    offset: int,
) -> tuple[list[JobRun], int]:
    stmt = select(JobRun).where(JobRun.type.in_(COLLECT_JOB_TYPES))
    count_stmt = select(func.count(JobRun.id)).where(JobRun.type.in_(COLLECT_JOB_TYPES))
    if plan_id:
        subtask_ids = select(CollectSubtask.id).where(CollectSubtask.plan_id == plan_id)
        stmt = stmt.where(JobRun.payload["subtask_id"].as_string().in_(subtask_ids))
        count_stmt = count_stmt.where(JobRun.payload["subtask_id"].as_string().in_(subtask_ids))
    if status:
        stmt = stmt.where(JobRun.status == status)
        count_stmt = count_stmt.where(JobRun.status == status)
    total = (await session.scalar(count_stmt)) or 0
    stmt = stmt.order_by(JobRun.created_at.desc(), JobRun.id.desc()).limit(limit).offset(offset)
    return list((await session.scalars(stmt)).all()), total


async def get_run(session: AsyncSession, run_id: str) -> JobRun | None:
    return (await session.scalars(select(JobRun).where(JobRun.id == run_id))).first()


async def list_events_after(
    session: AsyncSession, run_id: str, after_seq: int, *, limit: int = 200
) -> list[JobEvent]:
    """C8 事件游标：只取 seq > after_seq 的新事件（按 seq 升序）。"""
    stmt = (
        select(JobEvent)
        .where(JobEvent.run_id == run_id, JobEvent.seq > after_seq)
        # guard: allow-DB-008 组合索引 ix_job_event_run_seq(run_id, seq) 已覆盖
        .order_by(JobEvent.seq)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def list_events(session: AsyncSession, run_id: str) -> list[JobEvent]:
    stmt = select(JobEvent).where(JobEvent.run_id == run_id).limit(200)
    # guard: allow-DB-008 组合索引 ix_job_event_run_seq(run_id, seq) 已覆盖
    stmt = stmt.order_by(JobEvent.seq)
    return list((await session.scalars(stmt)).all())


async def list_runs_by_ids(session: AsyncSession, ids: list[str]) -> list[JobRun]:
    """按 id 批量取执行记录（批量状态轮询用，上限由调用方控制）。"""
    stmt = (
        select(JobRun)
        .where(JobRun.type.in_(COLLECT_JOB_TYPES), JobRun.id.in_(ids))
        .limit(len(ids))
    )
    return list((await session.scalars(stmt)).all())
