"""采集计划路由：CRUD、停用、手动触发。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import PlanDetailOut, PlanIn, PlanOut, PlanQuery, PlanUpdate, TriggerResultOut
from ._deps import CanRead, CanWrite, CooldownDep, SessionDep

router = make_router()


@router.get("/plans", response_model=Envelope[PageData[PlanOut]], summary="采集计划列表")
async def list_plans(
    q: Annotated[PlanQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[PlanOut]]:
    items, total = await service.list_plans(session, q)
    return ok(page_data(items, total, q))


@router.get("/plans/{plan_id}", response_model=Envelope[PlanDetailOut], summary="采集计划详情")
async def get_plan(plan_id: str, session: SessionDep, _user: CanRead) -> Envelope[PlanDetailOut]:
    return ok(await service.get_plan_detail(session, plan_id))


@router.post("/plans", response_model=Envelope[PlanDetailOut], summary="新建采集计划")
async def create_plan(
    payload: PlanIn, session: SessionDep, _user: CanWrite
) -> Envelope[PlanDetailOut]:
    return ok(await service.create_plan(session, payload), msg="已创建")


@router.put("/plans/{plan_id}", response_model=Envelope[PlanDetailOut], summary="更新采集计划")
async def update_plan(
    plan_id: str, payload: PlanUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[PlanDetailOut]:
    return ok(await service.update_plan(session, plan_id, payload), msg="已更新")


@router.delete("/plans/{plan_id}", response_model=Envelope[None], summary="停用采集计划")
async def disable_plan(plan_id: str, session: SessionDep, _user: CanWrite) -> Envelope[None]:
    await service.disable_plan(session, plan_id)
    return ok(None, msg="已停用")


@router.post(
    "/plans/{plan_id}/trigger", response_model=Envelope[TriggerResultOut], summary="手动触发一轮"
)
async def trigger_plan(
    plan_id: str, session: SessionDep, cooldown: CooldownDep, _user: CanWrite
) -> Envelope[TriggerResultOut]:
    return ok(await service.trigger_plan(session, plan_id, cooldown), msg="已入队")
