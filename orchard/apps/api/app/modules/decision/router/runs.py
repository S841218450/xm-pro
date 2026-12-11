"""执行记录路由：列表 + 详情（含 job_event 时间线）。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.pagination import PageData, page_data
from app.core.response import Envelope, ok

from .. import service
from ..schemas import RunDetailOut, RunOut, RunQuery, RunStatusOut
from ._deps import CanRead, SessionDep

router = APIRouter()


@router.get("/runs", response_model=Envelope[PageData[RunOut]], summary="执行记录列表")
async def list_runs(
    q: Annotated[RunQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[RunOut]]:
    items, total = await service.list_runs(session, q)
    return ok(page_data(items, total, q))


@router.get(
    "/runs/{run_id}/status", response_model=Envelope[RunStatusOut], summary="执行状态（轮询）"
)
async def get_run_status(
    run_id: str, session: SessionDep, _user: CanRead
) -> Envelope[RunStatusOut]:
    """轮询专用：只返回状态/次数/完成时间，基础数据走详情接口。"""
    return ok(await service.get_run_status(session, run_id))


@router.get("/runs/{run_id}", response_model=Envelope[RunDetailOut], summary="执行详情")
async def get_run(run_id: str, session: SessionDep, _user: CanRead) -> Envelope[RunDetailOut]:
    return ok(await service.get_run_detail(session, run_id))
