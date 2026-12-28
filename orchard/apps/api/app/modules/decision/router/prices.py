"""价格时序路由：趋势序列 + 品种排行（只读）。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    PriceManualIn,
    PriceQuery,
    PriceSeriesOut,
    PriceSnapshotOut,
    PriceVarietyOut,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/prices/series", response_model=Envelope[PriceSeriesOut], summary="价格趋势序列")
async def price_series(
    q: Annotated[PriceQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PriceSeriesOut]:
    """按品种/产地/天数取时序；未给品种时取最近有数据的品种。"""
    return ok(await service.get_series(session, q))


@router.get(
    "/prices/varieties",
    response_model=Envelope[list[PriceVarietyOut]],
    summary="有数据的品种",
)
async def price_varieties(
    q: Annotated[PriceQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[list[PriceVarietyOut]]:
    """列出近 N 天有价格数据的品种（供前端选择器与涨跌榜）。"""
    return ok(await service.list_varieties(session, q))


@router.post(
    "/prices",
    response_model=Envelope[PriceSnapshotOut],
    summary="人工录入行情",
)
async def create_price(
    payload: PriceManualIn, session: SessionDep, _user: CanWrite
) -> Envelope[PriceSnapshotOut]:
    """采集关闭时手工录一条产地行情（source=manual，同一采样时刻幂等）。"""
    return ok(await service.create_price(session, payload), msg="已录入")
