"""执行记录业务：列表/详情、关键词进度、原始行、过滤统计与失败快照预览。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.files import read_text
from app.core.http.error_codes import (
    DECISION_ASSET_NOT_FOUND,
    DECISION_RAW_NOT_FOUND,
    DECISION_RUN_NOT_FOUND,
)
from app.core.http.exceptions import BizError
from app.modules.system.models import JobRun

from .. import repo
from ..schemas import (
    EventOut,
    FileAssetOut,
    FilterRuleCountOut,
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
    return RunStatusOut(
        status=run.status,
        attempts=run.attempts,
        finished_at=run.finished_at,
        stats=run.stats,
    )


async def get_run_progress(
    session: AsyncSession, run_id: str, after_seq: int = 0
) -> RunProgressOut:
    """C8 轻量增量轮询：状态/stats + after_seq 之后的新事件。"""
    run = await repo.get_run(session, run_id)
    if run is None:
        raise BizError(DECISION_RUN_NOT_FOUND, "执行记录不存在")
    rows = await repo.list_events_after(session, run_id, after_seq)
    return RunProgressOut(
        status=run.status,
        attempts=run.attempts,
        finished_at=run.finished_at,
        stats=run.stats,
        events=[EventOut.model_validate(row) for row in rows],
        last_seq=rows[-1].seq if rows else after_seq,
    )


async def list_run_statuses(session: AsyncSession, ids: list[str]) -> list[RunStatusItemOut]:
    """批量状态轮询：一次请求返回多行状态，避免列表轮询打 N 次接口。"""
    if not ids:
        return []
    rows = await repo.list_runs_by_ids(session, ids)
    return [
        RunStatusItemOut(
            id=run.id,
            status=run.status,
            attempts=run.attempts,
            finished_at=run.finished_at,
            stats=run.stats,
        )
        for run in rows
    ]


async def _require_run(session: AsyncSession, run_id: str) -> JobRun:
    run = await repo.get_run(session, run_id)
    if run is None:
        raise BizError(DECISION_RUN_NOT_FOUND, "执行记录不存在")
    return run


def _payload_title(payload: dict[str, Any] | None) -> str | None:
    """raw payload 由 pipeline 写入，标题用于列表列；缺失时留 None。"""
    if not payload:
        return None
    title = payload.get("title")
    return str(title) if title else None


def _raw_item_out(row: Any) -> RawItemOut:
    return RawItemOut(
        id=row.id,
        title=_payload_title(row.payload),
        source_url=row.source_url,
        fingerprint=row.fingerprint,
        filtered_by=row.filtered_by,
        fetched_at=row.fetched_at,
    )


async def get_run_keywords(session: AsyncSession, run_id: str) -> list[KeywordOut]:
    """关键词进度：搜索型按关键词逐行，列表型只有一行伪关键词 `*`。"""
    await _require_run(session, run_id)
    return [KeywordOut.model_validate(row) for row in await repo.list_keywords(session, run_id)]


async def list_run_raw(
    session: AsyncSession, run_id: str, q: RawQuery
) -> tuple[list[RawItemOut], int]:
    """本轮抓到的原始行（分页）；filtered=true 只看被规则挡掉的。"""
    await _require_run(session, run_id)
    rows, total = await repo.list_raw_items(
        session,
        run_id=run_id,
        filtered=q.filtered,
        limit=q.page_size,
        offset=q.offset,
    )
    return [_raw_item_out(row) for row in rows], total


async def get_run_raw(session: AsyncSession, raw_id: str) -> RawDetailOut:
    """原始行详情：完整解析 payload（排查解析/去重用）。"""
    row = await repo.get_raw_item(session, raw_id)
    if row is None:
        raise BizError(DECISION_RAW_NOT_FOUND, "采集原始行不存在")
    return RawDetailOut(
        id=row.id,
        title=_payload_title(row.payload),
        source_url=row.source_url,
        fingerprint=row.fingerprint,
        filtered_by=row.filtered_by,
        fetched_at=row.fetched_at,
        run_id=row.run_id,
        keyword_id=row.keyword_id,
        subtask_id=row.subtask_id,
        fingerprint_algo=row.fingerprint_algo,
        payload=dict(row.payload or {}),
    )


async def get_run_filters(session: AsyncSession, run_id: str) -> FilterStatsOut:
    """过滤统计：按规则 tag（含版本）聚合本轮被挡掉的行。"""
    await _require_run(session, run_id)
    total, by_rule = await repo.count_filters(session, run_id)
    filtered = sum(count for _tag, count in by_rule)
    return FilterStatsOut(
        total=total,
        filtered=filtered,
        passed=total - filtered,
        by_rule=[FilterRuleCountOut(tag=tag, count=count) for tag, count in by_rule],
    )


async def get_asset_detail(session: AsyncSession, asset_id: str) -> FileAssetOut:
    """失败快照预览：只回文本前 20KB，文件路径不外泄。"""
    row = await repo.get_asset(session, asset_id)
    if row is None:
        raise BizError(DECISION_ASSET_NOT_FOUND, "文件资产不存在")
    preview: str | None = None
    if row.content_type.startswith("text/") or "html" in row.content_type:
        preview = await read_text(row.path) or None
    return FileAssetOut(
        id=row.id,
        kind=row.kind,
        content_type=row.content_type,
        size_bytes=row.size_bytes,
        created_at=row.created_at,
        preview=preview,
    )
