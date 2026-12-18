"""生产计划数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import WorkPlan, WorkTask


async def get_plan(session: AsyncSession, plan_id: str) -> WorkPlan | None:
    return (
        await session.scalars(select(WorkPlan).where(WorkPlan.id == plan_id))
    ).first()


async def count_plan_tasks(session: AsyncSession, plan_id: str) -> int:
    stmt = select(func.count(WorkTask.id)).where(WorkTask.plan_id == plan_id)
    return (await session.scalar(stmt)) or 0


async def list_plans(
    session: AsyncSession,
    *,
    keyword: str | None,
    plot_id: str | None,
    season: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[WorkPlan], int]:
    conditions: list[ColumnElement[bool]] = []
    if farm_id:
        conditions.append(WorkPlan.farm_id == farm_id)
    if keyword:
        conditions.append(WorkPlan.title.icontains(keyword))
    if plot_id:
        conditions.append(WorkPlan.plot_id == plot_id)
    if season:
        conditions.append(WorkPlan.season == season)
    total = (await session.scalar(select(func.count(WorkPlan.id)).where(*conditions))) or 0
    stmt = (
        select(WorkPlan)
        .where(*conditions)
        .order_by(WorkPlan.created_at.desc(), WorkPlan.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
