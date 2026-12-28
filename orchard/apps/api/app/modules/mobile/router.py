"""mobile 路由：今日页聚合 + 任务上报/历史（V1 /mobile/* 入口）。"""

from typing import Annotated

from fastapi import Depends, Header

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router
from app.db.session import SessionDep
from app.modules.auth.deps import CurrentUser
from app.modules.media import service as media_service
from app.modules.production import service as production_service
from app.modules.production.schemas import (
    TaskReportIn,
    TaskReportOut,
    TaskReportQuery,
    TaskReportResultOut,
    TaskStatusOut,
)

from . import service
from .schemas import MobileHomeOut

router = make_router(prefix="/mobile", tags=["mobile"])


@router.get("/home", response_model=Envelope[MobileHomeOut], summary="今日页聚合")
async def get_mobile_home(session: SessionDep, user: CurrentUser) -> Envelope[MobileHomeOut]:
    return ok(await service.get_home(session, user))


@router.post(
    "/tasks/{task_id}/report",
    response_model=Envelope[TaskReportResultOut],
    summary="任务上报（追加式）",
)
async def report_task(
    task_id: str,
    payload: TaskReportIn,
    session: SessionDep,
    user: CurrentUser,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1)],
) -> Envelope[TaskReportResultOut]:
    report, task, assets = await production_service.report_task(session, user, task_id, payload)
    data = TaskReportResultOut(
        report=TaskReportOut.model_validate(report),
        task=TaskStatusOut.model_validate(task),
        media=[await media_service.to_out(asset) for asset in assets],
    )
    return ok(data, msg="已上报")


@router.get(
    "/tasks/{task_id}/reports",
    response_model=Envelope[PageData[TaskReportOut]],
    summary="任务上报历史",
)
async def list_task_reports(
    task_id: str,
    q: Annotated[TaskReportQuery, Depends()],
    session: SessionDep,
    user: CurrentUser,
) -> Envelope[PageData[TaskReportOut]]:
    rows, total = await production_service.list_task_reports(session, user, task_id, q)
    items = [TaskReportOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


__all__ = ["router"]
