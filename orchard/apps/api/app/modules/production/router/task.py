"""农事排产路由：列表、详情、创建、更新、删除。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    WorkTaskDetailOut,
    WorkTaskIn,
    WorkTaskOut,
    WorkTaskQuery,
    WorkTaskUpdate,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/tasks", response_model=Envelope[PageData[WorkTaskOut]], summary="农事任务列表")
async def list_tasks(
    q: Annotated[WorkTaskQuery, Depends()],
    session: SessionDep,
    user: CanRead,
) -> Envelope[PageData[WorkTaskOut]]:
    rows, total = await service.list_tasks(session, user, q)
    items = [WorkTaskOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get(
    "/tasks/{task_id}", response_model=Envelope[WorkTaskDetailOut], summary="农事任务详情"
)
async def get_task(
    task_id: str, session: SessionDep, user: CanRead
) -> Envelope[WorkTaskDetailOut]:
    task = await service.get_task(session, user, task_id)
    return ok(WorkTaskDetailOut.model_validate(task))


@router.post("/tasks", response_model=Envelope[WorkTaskDetailOut], summary="新建农事任务")
async def create_task(
    payload: WorkTaskIn, session: SessionDep, user: CanWrite
) -> Envelope[WorkTaskDetailOut]:
    task = await service.create_task(session, user, payload)
    return ok(WorkTaskDetailOut.model_validate(task), msg="已创建")


@router.put(
    "/tasks/{task_id}", response_model=Envelope[WorkTaskDetailOut], summary="更新农事任务"
)
async def update_task(
    task_id: str, payload: WorkTaskUpdate, session: SessionDep, user: CanWrite
) -> Envelope[WorkTaskDetailOut]:
    task = await service.update_task(session, user, task_id, payload)
    return ok(WorkTaskDetailOut.model_validate(task), msg="已更新")


@router.delete("/tasks/{task_id}", response_model=Envelope[None], summary="删除农事任务")
async def delete_task(
    task_id: str, session: SessionDep, user: CanWrite
) -> Envelope[None]:
    await service.delete_task(session, user, task_id)
    return ok(None, msg="已删除")
