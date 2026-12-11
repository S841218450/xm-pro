"""采集模块数据访问：只拼 SQL，不做业务判断。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobEvent, JobRun

from .models import CollectPlan, CollectSubtask, GoodsPriceSnapshot


async def list_plans(
    session: AsyncSession,
    *,
    keyword: str | None,
    enabled: bool | None,
    limit: int,
    offset: int,
) -> tuple[list[CollectPlan], int]:
    conditions: list[ColumnElement[bool]] = []
    if keyword:
        conditions.append(CollectPlan.name.icontains(keyword))
    if enabled is not None:
        conditions.append(CollectPlan.enabled.is_(enabled))
    total = (await session.scalar(select(func.count(CollectPlan.id)).where(*conditions))) or 0
    stmt = (
        select(CollectPlan)
        .where(*conditions)
        .order_by(CollectPlan.created_at.desc(), CollectPlan.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def get_plan(session: AsyncSession, plan_id: str) -> CollectPlan | None:
    return (await session.scalars(select(CollectPlan).where(CollectPlan.id == plan_id))).first()


async def list_subtasks(session: AsyncSession, plan_id: str) -> list[CollectSubtask]:
    stmt = (
        select(CollectSubtask)
        .where(CollectSubtask.plan_id == plan_id, CollectSubtask.deleted_at.is_(None))
        .order_by(CollectSubtask.created_at)
        .limit(50)  # 单计划子任务数量有上限（≤ 采集器种类数）
    )
    return list((await session.scalars(stmt)).all())


async def count_subtasks(session: AsyncSession, plan_ids: list[str]) -> dict[str, int]:
    if not plan_ids:
        return {}
    rows = (
        await session.execute(
            select(CollectSubtask.plan_id, func.count(CollectSubtask.id))
            .where(CollectSubtask.plan_id.in_(plan_ids))
            .group_by(CollectSubtask.plan_id)
        )
    ).all()
    return {plan_id: count for plan_id, count in rows}


async def list_runs(
    session: AsyncSession,
    *,
    plan_id: str | None,
    status: str | None,
    limit: int,
    offset: int,
) -> tuple[list[JobRun], int]:
    stmt = select(JobRun).where(JobRun.type == "collect")
    count_stmt = select(func.count(JobRun.id)).where(JobRun.type == "collect")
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


async def list_events(session: AsyncSession, run_id: str) -> list[JobEvent]:
    stmt = select(JobEvent).where(JobEvent.run_id == run_id).limit(200)
    # guard: allow-DB-008 组合索引 ix_job_event_run_seq(run_id, seq) 已覆盖
    stmt = stmt.order_by(JobEvent.seq)
    return list((await session.scalars(stmt)).all())


async def list_price_points(
    session: AsyncSession,
    *,
    variety: str,
    region: str | None,
    since: datetime,
    limit: int,
) -> list[GoodsPriceSnapshot]:
    conditions: list[ColumnElement[bool]] = [
        GoodsPriceSnapshot.variety == variety,
        GoodsPriceSnapshot.sample_at >= since,
    ]
    if region:
        conditions.append(GoodsPriceSnapshot.region == region)
    stmt = (
        select(GoodsPriceSnapshot)
        .where(*conditions)
        .order_by(GoodsPriceSnapshot.sample_at)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def list_price_varieties(
    session: AsyncSession, *, since: datetime, limit: int
) -> list[tuple[str, int, str, datetime, str, list[str]]]:
    """每个品种的样本数、最新价格/时间/单位与产地列表（按最新时间倒序）。

    返回 (variety, samples, latest_price, latest_at, unit, regions)。
    """
    agg = (
        select(
            GoodsPriceSnapshot.variety,
            func.count(GoodsPriceSnapshot.id),
            func.max(GoodsPriceSnapshot.sample_at),
        )
        .where(GoodsPriceSnapshot.sample_at >= since)
        .group_by(GoodsPriceSnapshot.variety)
        .order_by(func.max(GoodsPriceSnapshot.sample_at).desc())
        .limit(limit)
    )
    result: list[tuple[str, int, str, datetime, str, list[str]]] = []
    for variety, samples, latest_at in (await session.execute(agg)).all():
        latest = (
            await session.scalars(
                select(GoodsPriceSnapshot)
                .where(
                    GoodsPriceSnapshot.variety == variety,
                    GoodsPriceSnapshot.sample_at == latest_at,
                )
                .order_by(GoodsPriceSnapshot.id)
                .limit(1)
            )
        ).first()
        if latest is None:
            continue
        regions = list(
            (
                await session.scalars(
                    select(GoodsPriceSnapshot.region)
                    .where(
                        GoodsPriceSnapshot.variety == variety,
                        GoodsPriceSnapshot.sample_at >= since,
                    )
                    .distinct()
                    .limit(20)
                )
            ).all()
        )
        result.append(
            (str(variety), int(samples), str(latest.price), latest_at, latest.unit, regions)
        )
    return result


async def list_runs_by_ids(session: AsyncSession, ids: list[str]) -> list[JobRun]:
    """按 id 批量取执行记录（批量状态轮询用，上限由调用方控制）。"""
    stmt = select(JobRun).where(JobRun.type == "collect", JobRun.id.in_(ids)).limit(len(ids))
    return list((await session.scalars(stmt)).all())
