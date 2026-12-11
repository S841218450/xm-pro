"""价格时序路由：趋势序列 + 品种排行（只读）。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.response import Envelope, ok

from .. import service
from ..schemas import PriceQuery, PriceSeriesOut, PriceVarietyOut
from ._deps import CanRead, SessionDep

router = APIRouter()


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
