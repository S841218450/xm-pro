"""文件资产：取单条与按保留期清理。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import FileAsset


async def get_asset(session: AsyncSession, asset_id: str) -> FileAsset | None:
    return (await session.scalars(select(FileAsset).where(FileAsset.id == asset_id))).first()


async def list_assets_before(
    session: AsyncSession, *, cutoff: datetime, limit: int
) -> list[FileAsset]:
    stmt = (
        select(FileAsset)
        .where(FileAsset.created_at < cutoff)
        .order_by(FileAsset.created_at)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
