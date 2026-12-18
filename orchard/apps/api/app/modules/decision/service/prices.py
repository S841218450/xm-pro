"""价格时序：趋势序列、品种排行与人工录入。"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import DECISION_DUPLICATE, DECISION_RUN_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..models import MANUAL_PRICE_SOURCE, GoodsPriceSnapshot
from ..schemas import (
    PriceManualIn,
    PricePointOut,
    PriceQuery,
    PriceSeriesOut,
    PriceSnapshotOut,
    PriceSummaryOut,
    PriceVarietyOut,
)


async def get_series(session: AsyncSession, q: PriceQuery) -> PriceSeriesOut:
    """某个品种的时间序列；未指定品种时取最近有数据的那一个。"""
    variety = q.variety
    if not variety:
        top = await repo.list_price_varieties(
            session, since=utc_now() - timedelta(days=q.days), limit=1, category=q.category
        )
        if not top:
            return PriceSeriesOut(
                variety="", region=q.region, summary=PriceSummaryOut(count=0)
            )
        variety = top[0][0]

    since = utc_now() - timedelta(days=q.days)
    rows = await repo.list_price_points(
        session, variety=variety, category=q.category, region=q.region, since=since, limit=2000
    )
    daily = _aggregate_daily(rows)
    unit = rows[0].unit if rows else ""
    points = [PricePointOut(sample_at=day, price=str(price), unit=unit) for day, price in daily]
    prices = [price for _day, price in daily]
    return PriceSeriesOut(
        variety=variety,
        region=q.region,
        unit=rows[0].unit if rows else None,
        points=points,
        summary=_summary(prices),
    )


def _aggregate_daily(rows: list[Any]) -> list[tuple[datetime, Decimal]]:
    """同一品种一天多条（多产区）按日均价合并；产区细节用 `region` 过滤。

    不做聚合的话，图上会出现同一天多个点的锯齿，涨跌幅也会被产区排序干扰。
    """
    buckets: dict[str, list[Decimal]] = defaultdict(list)
    for row in rows:
        buckets[row.sample_at.date().isoformat()].append(row.price)

    tzinfo = rows[0].sample_at.tzinfo if rows else None
    aggregated: list[tuple[datetime, Decimal]] = []
    for day, prices in sorted(buckets.items()):
        total = sum(prices, Decimal(0))
        average = (total / Decimal(len(prices))).quantize(Decimal("0.01"))
        aggregated.append((datetime.fromisoformat(day).replace(tzinfo=tzinfo), average))
    return aggregated


def _summary(prices: list[Decimal]) -> PriceSummaryOut:
    if not prices:
        return PriceSummaryOut(count=0)
    first, latest = prices[0], prices[-1]
    change = None
    if first > 0:
        change = float(round((latest - first) / first * 100, 2))
    return PriceSummaryOut(
        count=len(prices),
        first_price=str(first),
        latest_price=str(latest),
        min_price=str(min(prices)),
        max_price=str(max(prices)),
        change_pct=change,
    )


async def list_varieties(session: AsyncSession, q: PriceQuery) -> list[PriceVarietyOut]:
    rows = await repo.list_price_varieties(
        session,
        since=utc_now() - timedelta(days=q.days),
        limit=q.page_size,
        category=q.category,
    )
    return [
        PriceVarietyOut(
            variety=variety,
            category=category,
            regions=regions,
            samples=samples,
            latest_price=latest_price,
            latest_at=latest_at,
            unit=unit,
        )
        for variety, category, samples, latest_price, latest_at, unit, regions in rows
    ]


def require_series(series: PriceSeriesOut) -> PriceSeriesOut:
    """给调用方一个明确的 404（保留给未来的单品种页）。"""
    if not series.points:
        raise BizError(DECISION_RUN_NOT_FOUND, "暂无该品种的价格数据")
    return series


async def create_price(session: AsyncSession, payload: PriceManualIn) -> PriceSnapshotOut:
    """人工录入一条价格：source=manual，同一采样时刻重复录入报 2010。

    农资本地零售只能人工录（`category=fertilizer/pesticide`，`spec`/`store` 落 raw）。
    """
    existing = await repo.get_price_snapshot(
        session,
        source=MANUAL_PRICE_SOURCE,
        category=payload.category,
        region=payload.region,
        variety=payload.variety,
        sample_at=payload.sample_at,
    )
    if existing is not None:
        raise BizError(DECISION_DUPLICATE, "同一品种/产地/采样时刻的价格已录入")

    row = GoodsPriceSnapshot(
        source=MANUAL_PRICE_SOURCE,
        category=payload.category,
        region=payload.region,
        variety=payload.variety,
        price=payload.price,
        unit=payload.unit,
        sample_at=payload.sample_at,
        source_url=payload.source_url,
        raw={
            "manual": True,
            "spec": payload.spec,
            "store": payload.store,
        },
    )
    session.add(row)
    try:
        await session.flush()
    except IntegrityError:
        raise BizError(DECISION_DUPLICATE, "同一品种/产地/采样时刻的价格已录入") from None
    return PriceSnapshotOut(
        id=row.id,
        source=row.source,
        category=row.category,
        region=row.region,
        variety=row.variety,
        price=str(row.price),
        unit=row.unit,
        sample_at=row.sample_at,
    )
