"""政策/资讯（基底表）查询与已读标记。"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import DECISION_INFO_NOT_FOUND
from app.core.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..schemas import InfoOut, InfoQuery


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
