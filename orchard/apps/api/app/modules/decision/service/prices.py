"""价格时序查询：趋势序列与品种排行（只读）。"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import DECISION_RUN_NOT_FOUND
from app.core.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..schemas import (
    PricePointOut,
    PriceQuery,
    PriceSeriesOut,
    PriceSummaryOut,
    PriceVarietyOut,
)


async def get_series(session: AsyncSession, q: PriceQuery) -> PriceSeriesOut:
    """某个品种的时间序列；未指定品种时取最近有数据的那一个。"""
    variety = q.variety
    if not variety:
        top = await repo.list_price_varieties(
            session, since=utc_now() - timedelta(days=q.days), limit=1
        )
        if not top:
            return PriceSeriesOut(
                variety="", region=q.region, summary=PriceSummaryOut(count=0)
            )
        variety = top[0][0]

    since = utc_now() - timedelta(days=q.days)
    rows = await repo.list_price_points(
        session, variety=variety, region=q.region, since=since, limit=2000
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
        session, since=utc_now() - timedelta(days=q.days), limit=q.page_size
    )
    return [
        PriceVarietyOut(
            variety=variety,
            regions=regions,
            samples=samples,
            latest_price=latest_price,
            latest_at=latest_at,
            unit=unit,
        )
        for variety, samples, latest_price, latest_at, unit, regions in rows
    ]


def require_series(series: PriceSeriesOut) -> PriceSeriesOut:
    """给调用方一个明确的 404（保留给未来的单品种页）。"""
    if not series.points:
        raise BizError(DECISION_RUN_NOT_FOUND, "暂无该品种的价格数据")
    return series
