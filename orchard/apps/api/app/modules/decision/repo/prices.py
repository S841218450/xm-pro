"""产地行情价格时序：点位与品种聚合。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import GoodsPriceSnapshot


async def get_price_snapshot(
    session: AsyncSession,
    *,
    source: str,
    category: str,
    region: str,
    variety: str,
    sample_at: datetime,
) -> GoodsPriceSnapshot | None:
    """按唯一键取一条快照（人工录入判重用）。"""
    stmt = select(GoodsPriceSnapshot).where(
        GoodsPriceSnapshot.source == source,
        GoodsPriceSnapshot.category == category,
        GoodsPriceSnapshot.region == region,
        GoodsPriceSnapshot.variety == variety,
        GoodsPriceSnapshot.sample_at == sample_at,
    )
    return (await session.scalars(stmt)).first()


async def existing_price_keys(
    session: AsyncSession, *, source: str, sample_ats: list[datetime]
) -> list[tuple[str, str, str, datetime]]:
    """按页批量取价格唯一键（分类/地区/品种/采样时间），避免逐条查询。

    查询范围限定在本页出现过的 `sample_at` 集合，不扫全表。
    """
    unique = list(dict.fromkeys(sample_ats))
    if not unique:
        return []
    stmt = select(
        GoodsPriceSnapshot.category,
        GoodsPriceSnapshot.region,
        GoodsPriceSnapshot.variety,
        GoodsPriceSnapshot.sample_at,
    ).where(
        GoodsPriceSnapshot.source == source,
        GoodsPriceSnapshot.sample_at.in_(unique),
    )
    rows = (await session.execute(stmt)).all()
    return [
        (str(category), str(region), str(variety), sample_at)
        for category, region, variety, sample_at in rows
    ]


async def list_price_points(
    session: AsyncSession,
    *,
    variety: str,
    category: str | None,
    region: str | None,
    since: datetime,
    limit: int,
) -> list[GoodsPriceSnapshot]:
    conditions: list[ColumnElement[bool]] = [
        GoodsPriceSnapshot.variety == variety,
        GoodsPriceSnapshot.sample_at >= since,
    ]
    if category:
        conditions.append(GoodsPriceSnapshot.category == category)
    if region:
        conditions.append(GoodsPriceSnapshot.region == region)
    stmt = (
        select(GoodsPriceSnapshot)
        .where(*conditions)
        .order_by(GoodsPriceSnapshot.sample_at)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def list_price_varieties(
    session: AsyncSession, *, since: datetime, limit: int, category: str | None = None
) -> list[tuple[str, str, int, str, datetime, str, list[str]]]:
    """每个品种的样本数、最新价格/时间/单位与产地列表（按最新时间倒序）。

    返回 (variety, category, samples, latest_price, latest_at, unit, regions)。
    同名品种在不同分类下是两条记录（如「尿素」只在 fertilizer 出现）。
    """
    base = [GoodsPriceSnapshot.sample_at >= since]
    if category:
        base.append(GoodsPriceSnapshot.category == category)
    agg = (
        select(
            GoodsPriceSnapshot.variety,
            GoodsPriceSnapshot.category,
            func.count(GoodsPriceSnapshot.id),
            func.max(GoodsPriceSnapshot.sample_at),
        )
        .where(*base)
        .group_by(GoodsPriceSnapshot.variety, GoodsPriceSnapshot.category)
        .order_by(func.max(GoodsPriceSnapshot.sample_at).desc())
        .limit(limit)
    )
    rows = list((await session.execute(agg)).all())
    if not rows:
        return []

    varieties = list(dict.fromkeys(str(row[0]) for row in rows))
    categories = list(dict.fromkeys(str(row[1]) for row in rows))
    dates = list(dict.fromkeys(row[3] for row in rows))

    latest_rows = (
        await session.scalars(
            select(GoodsPriceSnapshot)
            .where(
                GoodsPriceSnapshot.variety.in_(varieties),
                GoodsPriceSnapshot.category.in_(categories),
                GoodsPriceSnapshot.sample_at.in_(dates),
            )
            .order_by(GoodsPriceSnapshot.id)
        )
    ).all()
    latest_map: dict[tuple[str, str, datetime], GoodsPriceSnapshot] = {}
    for snapshot in latest_rows:
        latest_map.setdefault(
            (snapshot.variety, snapshot.category, snapshot.sample_at), snapshot
        )

    region_rows = (
        await session.execute(
            select(
                GoodsPriceSnapshot.variety,
                GoodsPriceSnapshot.category,
                GoodsPriceSnapshot.region,
            )
            .where(
                GoodsPriceSnapshot.variety.in_(varieties),
                GoodsPriceSnapshot.category.in_(categories),
                GoodsPriceSnapshot.sample_at >= since,
            )
            .distinct()
        )
    ).all()
    region_map: dict[tuple[str, str], list[str]] = {}
    for variety, category, region in region_rows:
        bucket = region_map.setdefault((str(variety), str(category)), [])
        if len(bucket) < 20:
            bucket.append(str(region))

    result: list[tuple[str, str, int, str, datetime, str, list[str]]] = []
    for variety, variety_category, samples, latest_at in rows:
        latest = latest_map.get((str(variety), str(variety_category), latest_at))
        if latest is None:
            continue
        result.append(
            (
                str(variety),
                str(variety_category),
                int(samples),
                str(latest.price),
                latest_at,
                latest.unit,
                region_map.get((str(variety), str(variety_category)), []),
            )
        )
    return result
