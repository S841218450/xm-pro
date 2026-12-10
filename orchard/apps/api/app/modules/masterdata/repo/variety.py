"""品种数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CropVariety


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
