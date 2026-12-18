"""销售台账业务：归属果园解析、引用校验、编排（flush 不 commit）。

数据范围（H5-0）：范围账号（farm_id 非空）列表注入果园过滤、详情/更新
校验归属，越权统一 1106；全局账号（farm_id 空）行为不变，创建时以
payload.farm_id 指定归属。账目口径（家庭经营定位 §5）：只追加不物理删，
V1 仅可翻转已收/未收。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import SALE_ORDER_NOT_FOUND, SALE_REF_NOT_FOUND, SCOPE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id
from app.modules.masterdata import repo as masterdata_repo

from . import repo
from .models import SalesOrder
from .schemas import SalesOrderIn, SalesOrderPaidUpdate, SalesOrderQuery


async def _require_farm(session: AsyncSession, farm_id: str) -> None:
    farm = await masterdata_repo.get_farm(session, farm_id)
    if farm is None:
        raise BizError(SALE_REF_NOT_FOUND, f"果园不存在或已删除：{farm_id}")


async def _require_customer(session: AsyncSession, customer_id: str) -> None:
    customer = await masterdata_repo.get_customer(session, customer_id)
    if customer is None or customer.deleted_at is not None:
        raise BizError(SALE_REF_NOT_FOUND, f"客户不存在或已删除：{customer_id}")


async def list_sales_orders(
    session: AsyncSession, user: AuthedUser, q: SalesOrderQuery
) -> tuple[list[SalesOrder], int]:
    return await repo.list_sales_orders(
        session,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )


async def create_sales_order(
    session: AsyncSession, user: AuthedUser, payload: SalesOrderIn
) -> SalesOrder:
    # 归属果园：范围账号以登录归属为准（传参不可放宽），全局账号必填
    farm_id = user.farm_id if user.farm_id is not None else payload.farm_id
    if farm_id is None:
        raise BizError(SALE_REF_NOT_FOUND, "缺少台账归属果园：全局账号需传 farm_id")
    await _require_farm(session, farm_id)
    if payload.customer_id:
        await _require_customer(session, payload.customer_id)
    data = payload.model_dump()
    data["farm_id"] = farm_id
    order = SalesOrder(**data)
    session.add(order)
    await session.flush()
    return order


async def get_sales_order(session: AsyncSession, user: AuthedUser, order_id: str) -> SalesOrder:
    order = await repo.get_sales_order(session, order_id)
    if order is None:
        if user.farm_id is None:
            raise BizError(SALE_ORDER_NOT_FOUND, f"台账记录不存在：{order_id}")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "台账记录不存在或不属于当前果园")
    ensure_farm_scope(user, order.farm_id)
    return order


async def update_sales_order_paid(
    session: AsyncSession, user: AuthedUser, order_id: str, payload: SalesOrderPaidUpdate
) -> SalesOrder:
    order = await get_sales_order(session, user, order_id)
    order.paid = payload.paid
    await session.flush()
    return order
