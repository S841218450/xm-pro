"""员工路由：路径前缀由上层聚合注入，此处只写资源内路径。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import EmployeeIn, EmployeeOut, EmployeeQuery, EmployeeUpdate
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/employees", response_model=Envelope[PageData[EmployeeOut]], summary="员工列表")
async def list_employees(
    q: Annotated[EmployeeQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[EmployeeOut]]:
    rows, total = await service.list_employees(session, q)
    items = [EmployeeOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/employees/{employee_id}", response_model=Envelope[EmployeeOut], summary="员工详情")
async def get_employee(
    employee_id: str, session: SessionDep, _user: CanRead
) -> Envelope[EmployeeOut]:
    employee = await service.get_employee(session, employee_id)
    return ok(EmployeeOut.model_validate(employee))


@router.post("/employees", response_model=Envelope[EmployeeOut], summary="新建员工")
async def create_employee(
    payload: EmployeeIn, session: SessionDep, _user: CanWrite
) -> Envelope[EmployeeOut]:
    employee = await service.create_employee(session, payload)
    return ok(EmployeeOut.model_validate(employee), msg="已创建")


@router.put("/employees/{employee_id}", response_model=Envelope[EmployeeOut], summary="更新员工")
async def update_employee(
    employee_id: str, payload: EmployeeUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[EmployeeOut]:
    employee = await service.update_employee(session, employee_id, payload)
    return ok(EmployeeOut.model_validate(employee), msg="已更新")


@router.delete(
    "/employees/{employee_id}", response_model=Envelope[None], summary="删除员工（软删）"
)
async def delete_employee(
    employee_id: str, session: SessionDep, _user: CanWrite
) -> Envelope[None]:
    await service.delete_employee(session, employee_id)
    return ok(None, msg="已删除")
