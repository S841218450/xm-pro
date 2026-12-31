"""执行记录路由：列表 + 详情（含 job_event 时间线）。"""

from typing import Annotated

from fastapi import Depends, Query

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    FileAssetOut,
    FilterStatsOut,
    KeywordOut,
    RawDetailOut,
    RawItemOut,
    RawQuery,
    RunDetailOut,
    RunOut,
    RunProgressOut,
    RunQuery,
    RunStatusItemOut,
    RunStatusOut,
)
from ._deps import CanRead, SessionDep

router = make_router()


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


@router.get(
    "/runs/{run_id}/progress",
    response_model=Envelope[RunProgressOut],
    summary="执行进度（轻量增量轮询）",
)
async def get_run_progress(
    run_id: str,
    session: SessionDep,
    _user: CanRead,
    after_seq: int = Query(0, ge=0),
) -> Envelope[RunProgressOut]:
    """C8：状态 + stats + after_seq 之后的新事件；终态由前端再拉全量详情。"""
    return ok(await service.get_run_progress(session, run_id, after_seq))


@router.get("/runs/{run_id}", response_model=Envelope[RunDetailOut], summary="执行详情")
async def get_run(run_id: str, session: SessionDep, _user: CanRead) -> Envelope[RunDetailOut]:
    return ok(await service.get_run_detail(session, run_id))


@router.get(
    "/runs/{run_id}/keywords",
    response_model=Envelope[list[KeywordOut]],
    summary="执行关键词进度",
)
# guard: allow-API-002 关键词行数受关键词上限约束（≤50），不是可分页资源
async def get_run_keywords(
    run_id: str, session: SessionDep, _user: CanRead
) -> Envelope[list[KeywordOut]]:
    """按 seq 返回本轮关键词/分页游标；列表型采集器只有伪关键词 `*`。"""
    return ok(await service.get_run_keywords(session, run_id))


@router.get(
    "/runs/{run_id}/raw",
    response_model=Envelope[PageData[RawItemOut]],
    summary="执行原始行",
)
async def list_run_raw(
    run_id: str,
    q: Annotated[RawQuery, Depends()],
    session: SessionDep,
    _user: CanRead,
) -> Envelope[PageData[RawItemOut]]:
    """本轮抓到的原始行（分页，可按是否被过滤筛）；payload 走详情接口。"""
    items, total = await service.list_run_raw(session, run_id, q)
    return ok(page_data(items, total, q))


@router.get(
    "/raw/{raw_id}",
    response_model=Envelope[RawDetailOut],
    summary="原始行详情",
)
async def get_raw_item(
    raw_id: str, session: SessionDep, _user: CanRead
) -> Envelope[RawDetailOut]:
    """完整 payload（解析字段/指纹/过滤标记），用于复盘与调规则。"""
    return ok(await service.get_run_raw(session, raw_id))


@router.get(
    "/runs/{run_id}/filters",
    response_model=Envelope[FilterStatsOut],
    summary="执行过滤统计",
)
async def get_run_filters(
    run_id: str, session: SessionDep, _user: CanRead
) -> Envelope[FilterStatsOut]:
    """按规则 tag（含版本）聚合被挡掉的行数。"""
    return ok(await service.get_run_filters(session, run_id))


@router.get(
    "/assets/{asset_id}",
    response_model=Envelope[FileAssetOut],
    summary="失败快照预览",
)
async def get_asset(
    asset_id: str, session: SessionDep, _user: CanRead
) -> Envelope[FileAssetOut]:
    """失败页面前 20KB 文本预览（文件路径不外泄）。"""
    return ok(await service.get_asset_detail(session, asset_id))
