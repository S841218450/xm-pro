"""员工数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Employee


async def get_employee(session: AsyncSession, employee_id: str) -> Employee | None:
    return (
        await session.scalars(
            select(Employee).where(
                Employee.id == employee_id, Employee.deleted_at.is_(None)
            )
        )
    ).first()


async def list_employees(
    session: AsyncSession,
    *,
    keyword: str | None,
    status: str | None,
    limit: int,
    offset: int,
) -> tuple[list[Employee], int]:
    conditions: list[ColumnElement[bool]] = [Employee.deleted_at.is_(None)]
    if keyword:
        conditions.append(
            or_(Employee.name.icontains(keyword), Employee.phone.icontains(keyword))
        )
    if status:
        conditions.append(Employee.status == status)
    total = (await session.scalar(select(func.count(Employee.id)).where(*conditions))) or 0
    stmt = (
        select(Employee)
        .where(*conditions)
        .order_by(Employee.created_at.desc(), Employee.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
