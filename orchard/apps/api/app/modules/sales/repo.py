"""销售台账数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import SalesOrder


async def get_sales_order(session: AsyncSession, order_id: str) -> SalesOrder | None:
    return (
        await session.scalars(select(SalesOrder).where(SalesOrder.id == order_id))
    ).first()


async def list_sales_orders(
    session: AsyncSession,
    *,
    farm_id: str | None,
    limit: int,
    offset: int,
) -> tuple[list[SalesOrder], int]:
    conditions: list[ColumnElement[bool]] = []
    if farm_id:
        conditions.append(SalesOrder.farm_id == farm_id)
    total = (await session.scalar(select(func.count(SalesOrder.id)).where(*conditions))) or 0
    stmt = (
        select(SalesOrder)
        .where(*conditions)
        .order_by(SalesOrder.occurred_at.desc(), SalesOrder.id.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list((await session.scalars(stmt)).all())
    return rows, total
