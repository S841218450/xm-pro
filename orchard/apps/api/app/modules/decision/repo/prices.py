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
    region: str,
    variety: str,
    sample_at: datetime,
) -> GoodsPriceSnapshot | None:
    """按唯一键取一条快照（人工录入判重用）。"""
    stmt = select(GoodsPriceSnapshot).where(
        GoodsPriceSnapshot.source == source,
        GoodsPriceSnapshot.region == region,
        GoodsPriceSnapshot.variety == variety,
        GoodsPriceSnapshot.sample_at == sample_at,
    )
    return (await session.scalars(stmt)).first()


async def list_price_points(
    session: AsyncSession,
    *,
    variety: str,
    region: str | None,
    since: datetime,
    limit: int,
) -> list[GoodsPriceSnapshot]:
    conditions: list[ColumnElement[bool]] = [
        GoodsPriceSnapshot.variety == variety,
        GoodsPriceSnapshot.sample_at >= since,
    ]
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
    session: AsyncSession, *, since: datetime, limit: int
) -> list[tuple[str, int, str, datetime, str, list[str]]]:
    """每个品种的样本数、最新价格/时间/单位与产地列表（按最新时间倒序）。

    返回 (variety, samples, latest_price, latest_at, unit, regions)。
    """
    agg = (
        select(
            GoodsPriceSnapshot.variety,
            func.count(GoodsPriceSnapshot.id),
            func.max(GoodsPriceSnapshot.sample_at),
        )
        .where(GoodsPriceSnapshot.sample_at >= since)
        .group_by(GoodsPriceSnapshot.variety)
        .order_by(func.max(GoodsPriceSnapshot.sample_at).desc())
        .limit(limit)
    )
    result: list[tuple[str, int, str, datetime, str, list[str]]] = []
    for variety, samples, latest_at in (await session.execute(agg)).all():
        latest = (
            await session.scalars(
                select(GoodsPriceSnapshot)
                .where(
                    GoodsPriceSnapshot.variety == variety,
                    GoodsPriceSnapshot.sample_at == latest_at,
                )
                .order_by(GoodsPriceSnapshot.id)
                .limit(1)
            )
        ).first()
        if latest is None:
            continue
        regions = list(
            (
                await session.scalars(
                    select(GoodsPriceSnapshot.region)
                    .where(
                        GoodsPriceSnapshot.variety == variety,
                        GoodsPriceSnapshot.sample_at >= since,
                    )
                    .distinct()
                    .limit(20)
                )
            ).all()
        )
        result.append(
            (str(variety), int(samples), str(latest.price), latest_at, latest.unit, regions)
        )
    return result
