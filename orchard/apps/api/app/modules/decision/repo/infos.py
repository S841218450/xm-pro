"""政策/资讯（采集基底表）：列表与详情。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ColumnElement, func, select, update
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


async def existing_fingerprints(
    session: AsyncSession, *, subtask_id: str, fingerprints: list[str]
) -> set[str]:
    """按页批量取已存在的指纹，避免在 item 循环里逐条 SELECT。"""
    unique = list(dict.fromkeys(fingerprints))
    if not unique:
        return set()
    stmt = (
        select(CollectBaseItem.fingerprint)
        .where(
            CollectBaseItem.subtask_id == subtask_id,
            CollectBaseItem.fingerprint.in_(unique),
        )
        .limit(len(unique))
    )
    return set((await session.scalars(stmt)).all())


async def touch_base_items(
    session: AsyncSession, *, subtask_id: str, fingerprints: list[str], now: datetime
) -> None:
    """批量刷新已存在指纹的 last_seen_at（一条 UPDATE，不逐条取行）。"""
    unique = list(dict.fromkeys(fingerprints))
    if not unique:
        return
    await session.execute(
        update(CollectBaseItem)
        .where(
            CollectBaseItem.subtask_id == subtask_id,
            CollectBaseItem.fingerprint.in_(unique),
        )
        .values(last_seen_at=now)
    )
