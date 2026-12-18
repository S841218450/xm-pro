"""mobile 聚合数据访问：跨模块只读 SQL，不含业务判断。"""

from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.masterdata.models import Employee, Plot
from app.modules.production.models import ScoutingRecord, WorkTask

OPEN_STATUSES = ("planned", "assigned", "doing")


async def count_today_tasks(
    session: AsyncSession, *, farm_id: str | None, start: datetime, end: datetime
) -> tuple[int, int]:
    """今日计划任务总数与其中已完成数（进度块口径）。"""
    conditions: list[ColumnElement[bool]] = [
        WorkTask.planned_at >= start,
        WorkTask.planned_at < end,
    ]
    if farm_id:
        conditions.append(WorkTask.farm_id == farm_id)
    total = (await session.scalar(select(func.count(WorkTask.id)).where(*conditions))) or 0
    done = (
        await session.scalar(
            select(func.count(WorkTask.id)).where(*conditions, WorkTask.status == "done")
        )
    ) or 0
    return total, done


async def count_overdue_tasks(
    session: AsyncSession, *, farm_id: str | None, now: datetime
) -> int:
    """未完成且已过计划时间的任务数（含往日顺延）。"""
    conditions: list[ColumnElement[bool]] = [
        WorkTask.status.in_(OPEN_STATUSES),
        WorkTask.planned_at < now,
    ]
    if farm_id:
        conditions.append(WorkTask.farm_id == farm_id)
    return (await session.scalar(select(func.count(WorkTask.id)).where(*conditions))) or 0


async def list_open_tasks(
    session: AsyncSession,
    *,
    farm_id: str | None,
    until: datetime,
    limit: int,
    mine_assignee: str | None,
) -> list[WorkTask]:
    """待做任务：open 且 planned_at 不晚于 until；本人在前，其余按计划时间升序。"""
    conditions: list[ColumnElement[bool]] = [
        WorkTask.status.in_(OPEN_STATUSES),
        WorkTask.planned_at <= until,
    ]
    if farm_id:
        conditions.append(WorkTask.farm_id == farm_id)
    order: list[ColumnElement[Any]] = [WorkTask.planned_at.asc(), WorkTask.id.asc()]
    if mine_assignee:
        order.insert(0, case((WorkTask.assignee_id == mine_assignee, 0), else_=1))
    stmt = select(WorkTask).where(*conditions).order_by(*order).limit(limit)
    return list((await session.scalars(stmt)).all())


async def count_attention_scoutings(
    session: AsyncSession, *, farm_id: str | None, since: datetime
) -> int:
    """近窗口内 severity 非 low 的巡园记录数（预警块）。"""
    conditions: list[ColumnElement[bool]] = [
        ScoutingRecord.severity.in_(("medium", "high")),
        ScoutingRecord.found_at >= since,
    ]
    if farm_id:
        conditions.append(ScoutingRecord.farm_id == farm_id)
    return (await session.scalar(select(func.count(ScoutingRecord.id)).where(*conditions))) or 0


async def get_plot_names(session: AsyncSession, plot_ids: set[str]) -> dict[str, str]:
    """地块 id→名称（卡片展示用，空集合不发查询）。"""
    if not plot_ids:
        return {}
    rows = await session.scalars(select(Plot).where(Plot.id.in_(plot_ids)))
    return {row.id: row.name for row in rows.all()}


async def get_employee_names(session: AsyncSession, employee_ids: set[str]) -> dict[str, str]:
    """员工 id→姓名（卡片展示用，空集合不发查询）。"""
    if not employee_ids:
        return {}
    rows = await session.scalars(select(Employee).where(Employee.id.in_(employee_ids)))
    return {row.id: row.name for row in rows.all()}
