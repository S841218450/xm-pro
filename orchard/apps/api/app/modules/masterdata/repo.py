"""masterdata 模块数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import CropVariety, Farm, Plot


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
    session: AsyncSession, *, keyword: str | None, limit: int, offset: int
) -> tuple[list[Farm], int]:
    conditions: list[ColumnElement[bool]] = [Farm.deleted_at.is_(None)]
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


# ---- 地块 ----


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


# ---- 品种 ----


async def variety_name_exists(
    session: AsyncSession, name: str, exclude_id: str | None = None
) -> bool:
    stmt = select(func.count(CropVariety.id)).where(
        CropVariety.deleted_at.is_(None), CropVariety.name == name
    )
    if exclude_id is not None:
        stmt = stmt.where(CropVariety.id != exclude_id)
    return ((await session.scalar(stmt)) or 0) > 0


async def get_variety(session: AsyncSession, variety_id: str) -> CropVariety | None:
    return (
        await session.scalars(
            select(CropVariety).where(
                CropVariety.id == variety_id, CropVariety.deleted_at.is_(None)
            )
        )
    ).first()


async def list_varieties(
    session: AsyncSession, *, keyword: str | None, limit: int, offset: int
) -> tuple[list[CropVariety], int]:
    conditions: list[ColumnElement[bool]] = [CropVariety.deleted_at.is_(None)]
    if keyword:
        conditions.append(CropVariety.name.icontains(keyword))
    total = (await session.scalar(select(func.count(CropVariety.id)).where(*conditions))) or 0
    stmt = (
        select(CropVariety)
        .where(*conditions)
        .order_by(CropVariety.created_at.desc(), CropVariety.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
