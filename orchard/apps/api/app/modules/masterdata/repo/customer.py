"""客户数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Customer


async def customer_name_exists(
    session: AsyncSession, name: str, exclude_id: str | None = None
) -> bool:
    stmt = select(func.count(Customer.id)).where(
        Customer.deleted_at.is_(None), Customer.name == name
    )
    if exclude_id is not None:
        stmt = stmt.where(Customer.id != exclude_id)
    return ((await session.scalar(stmt)) or 0) > 0


async def get_customer(session: AsyncSession, customer_id: str) -> Customer | None:
    return (
        await session.scalars(
            select(Customer).where(
                Customer.id == customer_id, Customer.deleted_at.is_(None)
            )
        )
    ).first()


async def list_customers(
    session: AsyncSession,
    *,
    keyword: str | None,
    customer_type: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Customer], int]:
    conditions: list[ColumnElement[bool]] = [Customer.deleted_at.is_(None)]
    if keyword:
        conditions.append(
            or_(Customer.name.icontains(keyword), Customer.phone.icontains(keyword))
        )
    if customer_type:
        conditions.append(Customer.type == customer_type)
    total = (await session.scalar(select(func.count(Customer.id)).where(*conditions))) or 0
    stmt = (
        select(Customer)
        .where(*conditions)
        .order_by(Customer.created_at.desc(), Customer.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
