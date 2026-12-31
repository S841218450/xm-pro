"""转写 worker 执行层（状态回写/重试）：claim 之后调用，不负责抓取与引擎。

`begin_transcription` → 业务行 running；`complete_transcription` → 成功升级或失败退避。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.utils import utc_now
from app.modules.system import queue
from app.modules.system.models import JOB_FAILED, JOB_SUCCEEDED, JobRun

from ..models import CollectBaseItem
from .contract import TranscriptionResult
from .state import apply_transcript_patch, transcript_patch
from .states import TRANSCRIPT_FAILED, TRANSCRIPT_PENDING, TRANSCRIPT_RUNNING


async def begin_transcription(
    session: AsyncSession, run: JobRun
) -> CollectBaseItem | None:
    """job 已 claim：业务行置 running 并记一条开始事件；找不到业务行返回 None。"""
    item_id = str((run.payload or {}).get("base_item_id") or "")
    item = await session.get(CollectBaseItem, item_id) if item_id else None
    if item is None:
        return None
    item.transcript_state = TRANSCRIPT_RUNNING
    await queue.add_event(
        session,
        run.id,
        "transcription_started",
        "开始转写",
        payload={"video_id": (run.payload or {}).get("video_id", "")},
    )
    await session.flush()
    return item


async def complete_transcription(
    session: AsyncSession,
    item: CollectBaseItem,
    run: JobRun,
    result: TranscriptionResult,
    *,
    now: datetime | None = None,
) -> str:
    """应用转写结果：success 终态；失败按 attempts/max_attempts 退避或终态 failed。

    返回 job_run 的新状态（succeeded / pending / failed）。
    """
    current = now or utc_now()
    patch = transcript_patch(result, now=current)
    apply_transcript_patch(item, patch)
    if patch["transcript_state"] == "success":
        await queue.finish(
            session,
            run.id,
            status=JOB_SUCCEEDED,
            stats={
                "transcript_source": item.transcript_source,
                "transcript_model": item.transcript_model,
            },
            now=current,
        )
        await queue.add_event(session, run.id, "transcription_succeeded", "转写成功")
        await session.flush()
        return JOB_SUCCEEDED

    max_attempts = int((run.payload or {}).get("max_attempts") or 3)
    next_status = await queue.fail(
        session,
        run.id,
        (result.error or "转写失败")[:500],
        retry_cap=max_attempts,
        now=current,
    )
    item.transcript_state = TRANSCRIPT_FAILED if next_status == JOB_FAILED else TRANSCRIPT_PENDING
    await queue.add_event(
        session,
        run.id,
        "transcription_failed",
        "转写失败，已安排重试" if next_status != JOB_FAILED else "转写失败（终态）",
        level="warning" if next_status != JOB_FAILED else "error",
    )
    await session.flush()
    return next_status
