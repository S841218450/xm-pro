"""销售台账路由（V1 最小）：记一笔、列表、已收/未收翻转。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router
from app.core.permissions import SALES_READ, SALES_WRITE
from app.db.session import SessionDep
from app.modules.auth.deps import AuthedUser, require_permission

from . import service
from .schemas import (
    SalesOrderDetailOut,
    SalesOrderIn,
    SalesOrderOut,
    SalesOrderPaidUpdate,
    SalesOrderQuery,
)

CanRead = Annotated[AuthedUser, Depends(require_permission(SALES_READ))]
CanWrite = Annotated[AuthedUser, Depends(require_permission(SALES_WRITE))]

router = make_router(prefix="/admin/sales", tags=["sales"])


@router.get("/orders", response_model=Envelope[PageData[SalesOrderOut]], summary="销售台账列表")
async def list_sales_orders(
    q: Annotated[SalesOrderQuery, Depends()],
    session: SessionDep,
    user: CanRead,
) -> Envelope[PageData[SalesOrderOut]]:
    rows, total = await service.list_sales_orders(session, user, q)
    items = [SalesOrderOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.post("/orders", response_model=Envelope[SalesOrderDetailOut], summary="记一笔卖果收入")
async def create_sales_order(
    payload: SalesOrderIn, session: SessionDep, user: CanWrite
) -> Envelope[SalesOrderDetailOut]:
    order = await service.create_sales_order(session, user, payload)
    return ok(SalesOrderDetailOut.model_validate(order), msg="已记录")


@router.put(
    "/orders/{order_id}",
    response_model=Envelope[SalesOrderDetailOut],
    summary="翻转已收/未收标记",
)
async def update_sales_order_paid(
    order_id: str,
    payload: SalesOrderPaidUpdate,
    session: SessionDep,
    user: CanWrite,
) -> Envelope[SalesOrderDetailOut]:
    order = await service.update_sales_order_paid(session, user, order_id, payload)
    return ok(SalesOrderDetailOut.model_validate(order), msg="已更新")


__all__ = ["router"]
