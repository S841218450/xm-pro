"""政策/资讯（采集基底表）：列表与详情。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectBaseItem


async def list_infos(
    session: AsyncSession,
    *,
    info_type: str | None,
    keyword: str | None,
    unread_only: bool,
    since: datetime,
    limit: int,
    offset: int,
) -> tuple[list[CollectBaseItem], int]:
    conditions: list[ColumnElement[bool]] = [CollectBaseItem.first_seen_at >= since]
    if info_type:
        conditions.append(CollectBaseItem.info_type == info_type)
    if keyword:
        conditions.append(CollectBaseItem.title.icontains(keyword))
    if unread_only:
        conditions.append(CollectBaseItem.is_read.is_(False))
    total = (await session.scalar(select(func.count(CollectBaseItem.id)).where(*conditions))) or 0
    stmt = (
        select(CollectBaseItem)
        .where(*conditions)
        .order_by(CollectBaseItem.published_at.desc().nullslast(), CollectBaseItem.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def get_info(session: AsyncSession, info_id: str) -> CollectBaseItem | None:
    stmt = select(CollectBaseItem).where(CollectBaseItem.id == info_id)
    return (await session.scalars(stmt)).first()


async def get_info_by_fingerprint(
    session: AsyncSession, *, subtask_id: str, fingerprint: str
) -> CollectBaseItem | None:
    """按 (subtask_id, fingerprint) 取已有行（人工录入去重用）。"""
    stmt = select(CollectBaseItem).where(
        CollectBaseItem.subtask_id == subtask_id,
        CollectBaseItem.fingerprint == fingerprint,
    )
    return (await session.scalars(stmt)).first()
