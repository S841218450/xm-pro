"""农事排产数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import WorkTask


async def get_task(
    session: AsyncSession, task_id: str, *, for_update: bool = False
) -> WorkTask | None:
    stmt = select(WorkTask).where(WorkTask.id == task_id)
    if for_update:
        stmt = stmt.with_for_update()
    return (await session.scalars(stmt)).first()


async def list_tasks(
    session: AsyncSession,
    *,
    keyword: str | None,
    status: str | None,
    task_type: str | None,
    plot_id: str | None,
    plan_id: str | None,
    assignee_id: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[WorkTask], int]:
    conditions: list[ColumnElement[bool]] = []
    if farm_id:
        conditions.append(WorkTask.farm_id == farm_id)
    if keyword:
        conditions.append(WorkTask.title.icontains(keyword))
    if status:
        conditions.append(WorkTask.status == status)
    if task_type:
        conditions.append(WorkTask.type == task_type)
    if plot_id:
        conditions.append(WorkTask.plot_id == plot_id)
    if plan_id:
        conditions.append(WorkTask.plan_id == plan_id)
    if assignee_id:
        conditions.append(WorkTask.assignee_id == assignee_id)
    total = (await session.scalar(select(func.count(WorkTask.id)).where(*conditions))) or 0
    stmt = (
        select(WorkTask)
        .where(*conditions)
        .order_by(WorkTask.created_at.desc(), WorkTask.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
