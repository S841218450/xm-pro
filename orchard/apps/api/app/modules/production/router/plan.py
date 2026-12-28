"""生产计划路由：列表、详情、创建、更新、删除。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    WorkPlanDetailOut,
    WorkPlanIn,
    WorkPlanOut,
    WorkPlanQuery,
    WorkPlanUpdate,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/plans", response_model=Envelope[PageData[WorkPlanOut]], summary="生产计划列表")
async def list_plans(
    q: Annotated[WorkPlanQuery, Depends()],
    session: SessionDep,
    user: CanRead,
) -> Envelope[PageData[WorkPlanOut]]:
    rows, total = await service.list_plans(session, user, q)
    items = [WorkPlanOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get(
    "/plans/{plan_id}", response_model=Envelope[WorkPlanDetailOut], summary="生产计划详情"
)
async def get_plan(
    plan_id: str, session: SessionDep, user: CanRead
) -> Envelope[WorkPlanDetailOut]:
    plan = await service.get_plan(session, user, plan_id)
    return ok(WorkPlanDetailOut.model_validate(plan))


@router.post(
    "/plans", response_model=Envelope[WorkPlanDetailOut], summary="新建生产计划"
)
async def create_plan(
    payload: WorkPlanIn, session: SessionDep, user: CanWrite
) -> Envelope[WorkPlanDetailOut]:
    plan = await service.create_plan(session, user, payload)
    return ok(WorkPlanDetailOut.model_validate(plan), msg="已创建")


@router.put(
    "/plans/{plan_id}", response_model=Envelope[WorkPlanDetailOut], summary="更新生产计划"
)
async def update_plan(
    plan_id: str, payload: WorkPlanUpdate, session: SessionDep, user: CanWrite
) -> Envelope[WorkPlanDetailOut]:
    plan = await service.update_plan(session, user, plan_id, payload)
    return ok(WorkPlanDetailOut.model_validate(plan), msg="已更新")


@router.delete(
    "/plans/{plan_id}", response_model=Envelope[None], summary="删除生产计划"
)
async def delete_plan(
    plan_id: str, session: SessionDep, user: CanWrite
) -> Envelope[None]:
    await service.delete_plan(session, user, plan_id)
    return ok(None, msg="已删除")
