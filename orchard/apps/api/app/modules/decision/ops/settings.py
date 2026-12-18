"""采集开关：单行配置读写（空表即默认全开，不在读取时写库）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import COLLECT_COLLECTOR_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now

from ..collectors import list_collectors
from ..models import CollectSetting


async def get_setting(session: AsyncSession) -> CollectSetting:
    """取当前开关；没有配置行时返回默认（全开）的临时对象。"""
    stmt = select(CollectSetting).order_by(CollectSetting.created_at).limit(1)
    row = (await session.scalars(stmt)).first()
    return row or CollectSetting(enabled=True, disabled_collectors=[])


async def is_enabled(session: AsyncSession, collector_code: str | None = None) -> bool:
    """总开关 + 采集器开关是否都允许执行（不传 code 只看总开关）。"""
    setting = await get_setting(session)
    if not setting.enabled:
        return False
    return collector_code is None or collector_code not in setting.disabled_collectors


async def update_setting(
    session: AsyncSession, *, enabled: bool, disabled_collectors: list[str]
) -> CollectSetting:
    """更新开关；停用列表只接受已注册的采集器 code（防拼错静默失效）。"""
    known = {spec.code for spec in list_collectors(enabled_only=False)}
    unknown = [code for code in disabled_collectors if code not in known]
    if unknown:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在：{','.join(unknown)}")

    stmt = select(CollectSetting).order_by(CollectSetting.created_at).limit(1)
    row = (await session.scalars(stmt)).first()
    unique_disabled = list(dict.fromkeys(disabled_collectors))
    if row is None:
        row = CollectSetting(enabled=enabled, disabled_collectors=unique_disabled)
        session.add(row)
    else:
        row.enabled = enabled
        row.disabled_collectors = unique_disabled
        row.updated_at = utc_now()
    await session.flush()
    return row
