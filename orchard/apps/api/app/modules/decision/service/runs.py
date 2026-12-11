"""执行记录业务：列表与详情（含事件时间线）。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import DECISION_RUN_NOT_FOUND
from app.core.exceptions import BizError

from .. import repo
from ..schemas import (
    EventOut,
    RunDetailOut,
    RunOut,
    RunQuery,
    RunStatusItemOut,
    RunStatusOut,
)
from ._common import run_detail_out, run_out


async def list_runs(session: AsyncSession, q: RunQuery) -> tuple[list[RunOut], int]:
    rows, total = await repo.list_runs(
        session, plan_id=q.plan_id, status=q.status, limit=q.page_size, offset=q.offset
    )
    return [run_out(row) for row in rows], total


async def get_run_detail(session: AsyncSession, run_id: str) -> RunDetailOut:
    run = await repo.get_run(session, run_id)
    if run is None:
        raise BizError(DECISION_RUN_NOT_FOUND, "执行记录不存在")
    events = [EventOut.model_validate(event) for event in await repo.list_events(session, run_id)]
    return run_detail_out(run, events)


async def get_run_status(session: AsyncSession, run_id: str) -> RunStatusOut:
    """状态轮询：只返回 status/attempts/finished_at，不带业务明细。"""
    run = await repo.get_run(session, run_id)
    if run is None:
        raise BizError(DECISION_RUN_NOT_FOUND, "执行记录不存在")
    return RunStatusOut(status=run.status, attempts=run.attempts, finished_at=run.finished_at)


async def list_run_statuses(session: AsyncSession, ids: list[str]) -> list[RunStatusItemOut]:
    """批量状态轮询：一次请求返回多行状态，避免列表轮询打 N 次接口。"""
    if not ids:
        return []
    rows = await repo.list_runs_by_ids(session, ids)
    return [
        RunStatusItemOut(
            id=run.id, status=run.status, attempts=run.attempts, finished_at=run.finished_at
        )
        for run in rows
    ]
