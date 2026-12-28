"""客户业务：校验 + 编排，flush 不 commit。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import MD_NAME_EXISTS
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.core.validation import reject_null_fields

from .. import repo
from ..models import Customer
from ..schemas import CustomerIn, CustomerQuery, CustomerUpdate
from ._common import not_found

CUSTOMER_UPDATE_NULLABLE = frozenset({"phone", "level"})


async def list_customers(
    session: AsyncSession, q: CustomerQuery
) -> tuple[list[Customer], int]:
    return await repo.list_customers(
        session,
        keyword=q.keyword,
        customer_type=q.type,
        limit=q.page_size,
        offset=q.offset,
    )


async def create_customer(session: AsyncSession, payload: CustomerIn) -> Customer:
    if await repo.customer_name_exists(session, payload.name):
        raise BizError(MD_NAME_EXISTS, f"客户名称已存在：{payload.name}")
    customer = Customer(**payload.model_dump())
    session.add(customer)
    await session.flush()
    return customer


async def get_customer(session: AsyncSession, customer_id: str) -> Customer:
    customer = await repo.get_customer(session, customer_id)
    if customer is None:
        raise not_found("客户")
    return customer


async def update_customer(
    session: AsyncSession, customer_id: str, payload: CustomerUpdate
) -> Customer:
    customer = await get_customer(session, customer_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=CUSTOMER_UPDATE_NULLABLE)
    if "name" in data and data["name"] != customer.name:
        if await repo.customer_name_exists(session, data["name"], exclude_id=customer.id):
            raise BizError(MD_NAME_EXISTS, f"客户名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(customer, field, value)
    await session.flush()
    return customer


async def delete_customer(session: AsyncSession, customer_id: str) -> None:
    customer = await get_customer(session, customer_id)
    customer.deleted_at = utc_now()
    await session.flush()
