"""采集计划与子任务：列表/详情/计数查询。"""

from __future__ import annotations

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectPlan, CollectSubtask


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


async def list_enabled_plans(session: AsyncSession) -> list[CollectPlan]:
    """启用中的计划（手动按采集器触发时扫描用；计划数量有限）。"""
    stmt = (
        select(CollectPlan)
        .where(CollectPlan.enabled.is_(True))
        .order_by(CollectPlan.created_at)
        .limit(50)
    )
    return list((await session.scalars(stmt)).all())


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
