"""政策/资讯（基底表）：查询、已读标记与人工录入。"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import DECISION_DUPLICATE, DECISION_INFO_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..fingerprint import fingerprint_for
from ..models import MANUAL_SUBTASK_ID, CollectBaseItem
from ..schemas import InfoIn, InfoOut, InfoQuery


async def list_infos(session: AsyncSession, q: InfoQuery) -> tuple[list[InfoOut], int]:
    rows, total = await repo.list_infos(
        session,
        info_type=q.info_type,
        keyword=q.keyword,
        unread_only=q.unread_only,
        since=utc_now() - timedelta(days=q.days),
        limit=q.page_size,
        offset=q.offset,
    )
    return [InfoOut.model_validate(row) for row in rows], total


async def get_info(session: AsyncSession, info_id: str) -> InfoOut:
    row = await repo.get_info(session, info_id)
    if row is None:
        raise BizError(DECISION_INFO_NOT_FOUND, "政策/资讯不存在")
    return InfoOut.model_validate(row)


async def set_read(session: AsyncSession, info_id: str, read: bool = True) -> InfoOut:
    row = await repo.get_info(session, info_id)
    if row is None:
        raise BizError(DECISION_INFO_NOT_FOUND, "政策/资讯不存在")
    row.is_read = read
    await session.flush()
    return InfoOut.model_validate(row)


async def create_info(session: AsyncSession, payload: InfoIn) -> InfoOut:
    """人工录入一条政策/资讯：按指纹去重，写入基底表（不存原文）。"""
    now = utc_now()
    fingerprint = fingerprint_for(
        source_url=payload.source_url or None,
        title=payload.title,
        source_name=payload.author,
        published_at=payload.published_at,
    )
    existing = await repo.get_info_by_fingerprint(session, fingerprint=fingerprint)
    if existing is not None:
        raise BizError(DECISION_DUPLICATE, "该政策/资讯已存在（链接或标题+日期重复）")

    row = CollectBaseItem(
        subtask_id=MANUAL_SUBTASK_ID,
        fingerprint=fingerprint,
        info_type=payload.info_type,
        is_read=False,
        title=payload.title,
        author=payload.author,
        published_at=payload.published_at,
        summary=payload.summary,
        source_url=payload.source_url,
        first_seen_at=now,
        last_seen_at=now,
    )
    session.add(row)
    try:
        await session.flush()
    except IntegrityError:
        raise BizError(DECISION_DUPLICATE, "该政策/资讯已存在（链接或标题+日期重复）") from None
    return InfoOut.model_validate(row)


async def transcribe_info(session: AsyncSession, info_id: str, payload: Any) -> Any:
    """管理入口手动提交一条资讯的视频转写；平台未给时按 adapter 识别 source_url。"""
    from ..schemas import SubmitReceiptOut
    from ..transcription.adapters import ensure_builtin_adapters
    from ..transcription.contract import iter_adapters
    from ..transcription.submit import submit_transcription

    row = await repo.get_info(session, info_id)
    if row is None:
        raise BizError(DECISION_INFO_NOT_FOUND, "政策/资讯不存在")
    ensure_builtin_adapters()
    platform = payload.platform
    if not platform:
        for adapter in iter_adapters():
            if adapter.video_id_from_source(row.source_url or ""):
                platform = adapter.platforms[0]
                break
    receipt = await submit_transcription(
        session,
        item=row,
        platform=platform,
        request=dict(payload.request or {}),
        mode=payload.mode,
        run_id="manual",
    )
    return SubmitReceiptOut(**receipt.__dict__)
