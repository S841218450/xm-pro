"""执行记录路由：列表 + 详情（含 job_event 时间线）。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.pagination import PageData, page_data
from app.core.response import Envelope, ok

from .. import service
from ..schemas import RunDetailOut, RunOut, RunQuery, RunStatusItemOut, RunStatusOut
from ._deps import CanRead, SessionDep

router = APIRouter()


@router.get("/runs", response_model=Envelope[PageData[RunOut]], summary="执行记录列表")
async def list_runs(
    q: Annotated[RunQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[RunOut]]:
    items, total = await service.list_runs(session, q)
    return ok(page_data(items, total, q))


@router.get(
    "/runs/statuses",
    response_model=Envelope[list[RunStatusItemOut]],
    summary="批量执行状态（列表轮询）",
)
# guard: allow-API-002 批量状态按 ids 投影（≤100），不是分页资源列表
async def list_run_statuses(
    session: SessionDep,
    _user: CanRead,
    ids: str = "",
) -> Envelope[list[RunStatusItemOut]]:
    """一次拿多行状态（`ids=a,b,c`，最多 100 个），供列表在有进行中任务时轮询。"""
    wanted = [item for item in (part.strip() for part in ids.split(",")) if item]
    if len(wanted) > 100:
        wanted = wanted[:100]
    return ok(await service.list_run_statuses(session, wanted))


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
