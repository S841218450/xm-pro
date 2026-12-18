"""巡园/病虫害记录数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import ScoutingRecord


async def get_scouting_record(
    session: AsyncSession, record_id: str
) -> ScoutingRecord | None:
    return (
        await session.scalars(select(ScoutingRecord).where(ScoutingRecord.id == record_id))
    ).first()


async def list_scouting_records(
    session: AsyncSession,
    *,
    keyword: str | None,
    plot_id: str | None,
    severity: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[ScoutingRecord], int]:
    conditions: list[ColumnElement[bool]] = []
    if farm_id:
        conditions.append(ScoutingRecord.farm_id == farm_id)
    if keyword:
        conditions.append(ScoutingRecord.issue_type.icontains(keyword))
    if plot_id:
        conditions.append(ScoutingRecord.plot_id == plot_id)
    if severity:
        conditions.append(ScoutingRecord.severity == severity)
    total = (
        await session.scalar(select(func.count(ScoutingRecord.id)).where(*conditions))
    ) or 0
    stmt = (
        select(ScoutingRecord)
        .where(*conditions)
        .order_by(ScoutingRecord.created_at.desc(), ScoutingRecord.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
