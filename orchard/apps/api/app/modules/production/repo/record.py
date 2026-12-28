"""田间作业记录（用药/施肥）数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import WorkRecord


async def count_task_records(session: AsyncSession, task_id: str) -> int:
    stmt = select(func.count(WorkRecord.id)).where(WorkRecord.task_id == task_id)
    return (await session.scalar(stmt)) or 0


async def get_work_record(session: AsyncSession, record_id: str) -> WorkRecord | None:
    return (
        await session.scalars(select(WorkRecord).where(WorkRecord.id == record_id))
    ).first()


async def list_work_records(
    session: AsyncSession,
    *,
    keyword: str | None,
    plot_id: str | None,
    kind: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[WorkRecord], int]:
    conditions: list[ColumnElement[bool]] = []
    if farm_id:
        conditions.append(WorkRecord.farm_id == farm_id)
    if keyword:
        conditions.append(WorkRecord.material_name.icontains(keyword))
    if plot_id:
        conditions.append(WorkRecord.plot_id == plot_id)
    if kind:
        conditions.append(WorkRecord.kind == kind)
    total = (await session.scalar(select(func.count(WorkRecord.id)).where(*conditions))) or 0
    stmt = (
        select(WorkRecord)
        .where(*conditions)
        .order_by(WorkRecord.created_at.desc(), WorkRecord.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
