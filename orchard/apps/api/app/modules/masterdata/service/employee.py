"""员工业务：校验 + 编排，flush 不 commit。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.utils import utc_now

from .. import repo
from ..models import Employee
from ..schemas import EmployeeIn, EmployeeQuery, EmployeeUpdate
from ._common import not_found


async def list_employees(
    session: AsyncSession, q: EmployeeQuery
) -> tuple[list[Employee], int]:
    return await repo.list_employees(
        session, keyword=q.keyword, status=q.status, limit=q.page_size, offset=q.offset
    )


async def create_employee(session: AsyncSession, payload: EmployeeIn) -> Employee:
    employee = Employee(**payload.model_dump())
    session.add(employee)
    await session.flush()
    return employee


async def get_employee(session: AsyncSession, employee_id: str) -> Employee:
    employee = await repo.get_employee(session, employee_id)
    if employee is None:
        raise not_found("员工")
    return employee


async def update_employee(
    session: AsyncSession, employee_id: str, payload: EmployeeUpdate
) -> Employee:
    employee = await get_employee(session, employee_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(employee, field, value)
    await session.flush()
    return employee


async def delete_employee(session: AsyncSession, employee_id: str) -> None:
    employee = await get_employee(session, employee_id)
    employee.deleted_at = utc_now()
    await session.flush()
