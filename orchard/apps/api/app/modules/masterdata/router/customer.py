"""客户路由：路径前缀由上层聚合注入，此处只写资源内路径。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import CustomerIn, CustomerOut, CustomerQuery, CustomerUpdate
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/customers", response_model=Envelope[PageData[CustomerOut]], summary="客户列表")
async def list_customers(
    q: Annotated[CustomerQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[CustomerOut]]:
    rows, total = await service.list_customers(session, q)
    items = [CustomerOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/customers/{customer_id}", response_model=Envelope[CustomerOut], summary="客户详情")
async def get_customer(
    customer_id: str, session: SessionDep, _user: CanRead
) -> Envelope[CustomerOut]:
    customer = await service.get_customer(session, customer_id)
    return ok(CustomerOut.model_validate(customer))


@router.post("/customers", response_model=Envelope[CustomerOut], summary="新建客户")
async def create_customer(
    payload: CustomerIn, session: SessionDep, _user: CanWrite
) -> Envelope[CustomerOut]:
    customer = await service.create_customer(session, payload)
    return ok(CustomerOut.model_validate(customer), msg="已创建")


@router.put("/customers/{customer_id}", response_model=Envelope[CustomerOut], summary="更新客户")
async def update_customer(
    customer_id: str, payload: CustomerUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[CustomerOut]:
    customer = await service.update_customer(session, customer_id, payload)
    return ok(CustomerOut.model_validate(customer), msg="已更新")


@router.delete(
    "/customers/{customer_id}", response_model=Envelope[None], summary="删除客户（软删）"
)
async def delete_customer(
    customer_id: str, session: SessionDep, _user: CanWrite
) -> Envelope[None]:
    await service.delete_customer(session, customer_id)
    return ok(None, msg="已删除")
