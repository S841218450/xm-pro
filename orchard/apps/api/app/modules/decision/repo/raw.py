"""执行原始行：按 run 分页、按 id 取详情、过滤统计。"""

from __future__ import annotations

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectRawItem


def _run_conditions(run_id: str) -> list[ColumnElement[bool]]:
    return [CollectRawItem.run_id == run_id]


async def list_raw_items(
    session: AsyncSession,
    *,
    run_id: str,
    filtered: bool | None,
    limit: int,
    offset: int,
) -> tuple[list[CollectRawItem], int]:
    conditions = _run_conditions(run_id)
    if filtered is True:
        conditions.append(CollectRawItem.filtered_by.is_not(None))
    elif filtered is False:
        conditions.append(CollectRawItem.filtered_by.is_(None))
    total = (
        await session.scalar(select(func.count(CollectRawItem.id)).where(*conditions))
    ) or 0
    stmt = (
        select(CollectRawItem)
        .where(*conditions)
        .order_by(CollectRawItem.fetched_at.desc(), CollectRawItem.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def get_raw_item(session: AsyncSession, raw_id: str) -> CollectRawItem | None:
    stmt = select(CollectRawItem).where(CollectRawItem.id == raw_id)
    return (await session.scalars(stmt)).first()


async def count_filters(session: AsyncSession, run_id: str) -> tuple[int, list[tuple[str, int]]]:
    """返回 (总行数, [(filtered_by, 条数)])；filtered_by 已在写库时带规则版本。"""
    conditions = _run_conditions(run_id)
    total = (await session.scalar(select(func.count(CollectRawItem.id)).where(*conditions))) or 0
    by_rule = (
        await session.execute(
            select(CollectRawItem.filtered_by, func.count(CollectRawItem.id))
            .where(*conditions, CollectRawItem.filtered_by.is_not(None))
            .group_by(CollectRawItem.filtered_by)
        )
    ).all()
    return total, [(str(tag), int(count)) for tag, count in by_rule]
