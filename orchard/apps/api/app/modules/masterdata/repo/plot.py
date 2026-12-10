"""地块数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Plot


async def plot_name_exists(
    session: AsyncSession,
    farm_id: str,
    name: str,
    exclude_id: str | None = None,
) -> bool:
    stmt = select(func.count(Plot.id)).where(
        Plot.deleted_at.is_(None), Plot.farm_id == farm_id, Plot.name == name
    )
    if exclude_id is not None:
        stmt = stmt.where(Plot.id != exclude_id)
    return ((await session.scalar(stmt)) or 0) > 0


async def get_plot(session: AsyncSession, plot_id: str) -> Plot | None:
    return (
        await session.scalars(
            select(Plot).where(Plot.id == plot_id, Plot.deleted_at.is_(None))
        )
    ).first()


async def list_plots(
    session: AsyncSession,
    *,
    keyword: str | None,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Plot], int]:
    conditions: list[ColumnElement[bool]] = [Plot.deleted_at.is_(None)]
    if keyword:
        conditions.append(Plot.name.icontains(keyword))
    if farm_id:
        conditions.append(Plot.farm_id == farm_id)
    total = (await session.scalar(select(func.count(Plot.id)).where(*conditions))) or 0
    stmt = (
        select(Plot)
        .where(*conditions)
        .order_by(Plot.created_at.desc(), Plot.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
