"""media 数据访问：仅 SQL 组装，不含业务判断。"""

from datetime import datetime
from typing import Any, cast

from sqlalchemy import CursorResult, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .models import MediaAsset


async def get_asset(session: AsyncSession, asset_id: str) -> MediaAsset | None:
    return (
        await session.scalars(select(MediaAsset).where(MediaAsset.id == asset_id))
    ).first()


async def list_assets(session: AsyncSession, asset_ids: list[str]) -> list[MediaAsset]:
    if not asset_ids:
        return []
    rows = await session.scalars(
        select(MediaAsset).where(MediaAsset.id.in_(asset_ids)).limit(len(asset_ids))
    )
    return list(rows.all())


async def list_expired_temp(
    session: AsyncSession, *, now: datetime, limit: int
) -> list[MediaAsset]:
    """取一批已过期的临时媒体（按创建时间升序，逐个删对象后再删行）。"""
    stmt = (
        select(MediaAsset)
        .where(MediaAsset.status == "temp", MediaAsset.expires_at < now)
        .order_by(MediaAsset.created_at.asc())
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def claim_temp_asset(
    session: AsyncSession,
    asset_id: str,
    *,
    ref_type: str,
    ref_id: str,
) -> bool:
    """原子占用 temp 资源：只有一个事务能把 temp 改成 bound。"""
    stmt = (
        update(MediaAsset)
        .where(MediaAsset.id == asset_id, MediaAsset.status == "temp")
        .values(status="bound", ref_type=ref_type, ref_id=ref_id, expires_at=None)
    )
    result = cast(CursorResult[Any], await session.execute(stmt))
    return bool(result.rowcount)
