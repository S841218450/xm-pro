"""执行记录业务：列表与详情（含事件时间线）。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import DECISION_RUN_NOT_FOUND
from app.core.exceptions import BizError

from .. import repo
from ..schemas import EventOut, RunDetailOut, RunOut, RunQuery
from ._common import run_out


async def list_runs(session: AsyncSession, q: RunQuery) -> tuple[list[RunOut], int]:
    rows, total = await repo.list_runs(
        session, plan_id=q.plan_id, status=q.status, limit=q.page_size, offset=q.offset
    )
    return [run_out(row) for row in rows], total


async def get_run_detail(session: AsyncSession, run_id: str) -> RunDetailOut:
    run = await repo.get_run(session, run_id)
    if run is None:
        raise BizError(DECISION_RUN_NOT_FOUND, "执行记录不存在")
    events = await repo.list_events(session, run_id)
    return RunDetailOut(
        **run_out(run).model_dump(),
        events=[EventOut.model_validate(event) for event in events],
    )
