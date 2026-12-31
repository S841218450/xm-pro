"""采集 run 后自动提交转写：按 collector spec 的 transcription_platform 触发。

只对该 run 的 raw 命中的 base 条目调用 submit；submit 自身幂等（复用/重排）。
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.system.models import JobRun

from ..collectors import get_collector
from ..models import CollectBaseItem, CollectRawItem, CollectSubtask
from .submit import submit_transcription

AUTO_MODE = "subtitle_then_asr"
AUTO_LIMIT = 200


async def submit_after_collect(
    session: AsyncSession, *, run: JobRun, subtask: CollectSubtask
) -> int:
    """该 run 抓到的新增条目 → submit 转写；返回受理的条数（queued/reused）。"""
    spec = get_collector(subtask.collector_code)
    if spec is None or not spec.transcription_platform:
        return 0
    stmt = (
        select(CollectBaseItem)
        .join(
            CollectRawItem,
            (CollectRawItem.fingerprint == CollectBaseItem.fingerprint)
            & (CollectRawItem.subtask_id == CollectBaseItem.subtask_id),
        )
        .where(
            CollectRawItem.run_id == run.id,
            CollectRawItem.filtered_by.is_(None),
        )
        .distinct()
        .limit(AUTO_LIMIT)
    )
    items = list((await session.scalars(stmt)).all())
    accepted = 0
    for item in items:
        receipt = await submit_transcription(
            session, item=item, platform=spec.transcription_platform, mode=AUTO_MODE
        )
        if receipt.status in ("queued", "reused"):
            accepted += 1
    return accepted
