"""果园数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Farm, Plot


async def farm_name_exists(
    session: AsyncSession, name: str, exclude_id: str | None = None
) -> bool:
    stmt = select(func.count(Farm.id)).where(Farm.deleted_at.is_(None), Farm.name == name)
    if exclude_id is not None:
        stmt = stmt.where(Farm.id != exclude_id)
    return ((await session.scalar(stmt)) or 0) > 0


async def get_farm(session: AsyncSession, farm_id: str) -> Farm | None:
    return (
        await session.scalars(
            select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None))
        )
    ).first()


async def list_farms(
    session: AsyncSession,
    *,
    keyword: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Farm], int]:
    conditions: list[ColumnElement[bool]] = [Farm.deleted_at.is_(None)]
    if farm_id:
        conditions.append(Farm.id == farm_id)
    if keyword:
        conditions.append(Farm.name.icontains(keyword))
    total = (await session.scalar(select(func.count(Farm.id)).where(*conditions))) or 0
    stmt = (
        select(Farm)
        .where(*conditions)
        .order_by(Farm.created_at.desc(), Farm.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def count_active_plots(session: AsyncSession, farm_id: str) -> int:
    return (
        await session.scalar(
            select(func.count(Plot.id)).where(Plot.farm_id == farm_id, Plot.deleted_at.is_(None))
        )
    ) or 0
