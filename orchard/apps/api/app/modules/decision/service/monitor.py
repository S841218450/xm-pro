"""采集监控：开关、总览统计、按采集器手动触发。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from loguru import logger
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    DECISION_COLLECT_DISABLED,
)
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.modules.system import queue

from .. import repo
from ..collectors import get_collector, list_collectors
from ..constants import collect_job_type
from ..cooldown import CooldownStore
from ..ops import settings
from ..schemas import (
    CollectSwitchIn,
    CollectSwitchOut,
    LoginHoldReleaseOut,
    MonitorChannelOut,
    MonitorCooldownOut,
    MonitorLoginHoldOut,
    MonitorOverviewOut,
    MonitorTodayOut,
    MonitorWeekOut,
    TriggerResultOut,
)

TZ = ZoneInfo("Asia/Shanghai")


def day_start_utc(now: datetime) -> datetime:
    """本地（Asia/Shanghai）当日零点对应的 UTC 时刻。"""
    midnight = now.astimezone(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC)


async def monitor_overview(session: AsyncSession, cooldown: CooldownStore) -> MonitorOverviewOut:
    """监控页一张图：开关、今日/近 7 日统计、冷却、各采集器最后状态。"""
    now = utc_now()
    setting = await settings.get_setting(session)
    today = await repo.collect_counts(session, since=day_start_utc(now))
    week = await repo.collect_counts(session, since=now - timedelta(days=7))
    recent = await repo.recent_collect_status(session, limit=200)

    last_by_code: dict[str, str | None] = {}
    last_at_by_code: dict[str, datetime | None] = {}
    for scope_key, status, created_at in recent:  # 已按时间倒序：首次即最近一条
        if scope_key and scope_key not in last_by_code:
            last_by_code[scope_key] = status
            last_at_by_code[scope_key] = created_at

    specs = list_collectors(enabled_only=False)
    # Redis TTL 并行读取；单个失败降级为无冷却，避免总览被串行超时拖死
    ttls = await asyncio.gather(
        *(cooldown.ttl(spec.code) for spec in specs), return_exceptions=True
    )

    channels: list[MonitorChannelOut] = []
    cooldowns: list[MonitorCooldownOut] = []
    ttl_failed = False
    for spec, ttl in zip(specs, ttls, strict=True):
        if isinstance(ttl, BaseException):
            ttl_failed = True
            seconds_left = 0
        else:
            seconds_left = ttl
        if seconds_left > 0:
            cooldowns.append(
                MonitorCooldownOut(collector_code=spec.code, seconds_left=seconds_left)
            )
        channels.append(
            MonitorChannelOut(
                collector_code=spec.code,
                name=spec.name,
                risk_level=spec.risk_level.value,
                enabled=setting.enabled and spec.code not in setting.disabled_collectors,
                available=spec.enabled,
                last_status=last_by_code.get(spec.code),
                last_run_at=last_at_by_code.get(spec.code),
            )
        )
    if ttl_failed:
        logger.bind(component="monitor").warning("冷却 TTL 读取失败，总览按无冷却返回")

    return MonitorOverviewOut(
        enabled=setting.enabled,
        disabled_collectors=list(setting.disabled_collectors),
        today=MonitorTodayOut(
            runs=sum(today.values()),
            succeeded=today.get("succeeded", 0),
            partial=today.get("partial_failed", 0),
            failed=today.get("failed", 0),
            running=today.get("running", 0),
        ),
        week=MonitorWeekOut(
            runs=sum(week.values()),
            succeeded=week.get("succeeded", 0),
            partial=week.get("partial_failed", 0),
        ),
        cooldowns=cooldowns,
        login_holds=[
            MonitorLoginHoldOut(collector_code=code, failure_kind=kind)
            for code, kind in (setting.login_holds or {}).items()
        ],
        channels=channels,
    )


async def update_switches(session: AsyncSession, payload: CollectSwitchIn) -> CollectSwitchOut:
    row = await settings.update_setting(
        session,
        enabled=payload.enabled,
        disabled_collectors=payload.disabled_collectors,
    )
    return CollectSwitchOut(
        enabled=row.enabled,
        disabled_collectors=list(row.disabled_collectors),
        updated_at=row.updated_at,
    )


async def trigger_collector(
    session: AsyncSession, collector_code: str, cooldown: CooldownStore
) -> TriggerResultOut:
    """手动触发某采集器：所有启用计划中该采集器的启用子任务各入队一轮。"""
    if get_collector(collector_code) is None:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在：{collector_code}")
    if not await settings.is_enabled(session, collector_code):
        raise BizError(
            DECISION_COLLECT_DISABLED, "采集已关闭：先打开总开关与该采集器开关"
        )
    result = TriggerResultOut()
    if await cooldown.active(collector_code) or await settings.is_login_held(
        session, collector_code
    ):
        result.skipped.append(collector_code)
        return result

    batch = uuid4().hex[:12]
    for plan in await repo.list_enabled_plans(session):
        for subtask in await repo.list_subtasks(session, plan.id):
            if not subtask.enabled or subtask.collector_code != collector_code:
                continue
            try:
                async with session.begin_nested():
                    run = await queue.enqueue(
                        session,
                        type_=collect_job_type(subtask.collector_type),
                        payload={"subtask_id": subtask.id, "batch": batch, "manual": True},
                        scope_key=collector_code,
                        dedupe_key=f"collect:{subtask.id}:{batch}",
                    )
                result.run_ids.append(run.id)
            except IntegrityError:
                result.skipped.append(subtask.collector_code)
    return result


async def release_collector_login_hold(
    session: AsyncSession, collector_code: str
) -> LoginHoldReleaseOut:
    """人工确认已重新登录后解除 hold；幂等，解除后由调度按常规恢复入队。"""
    if get_collector(collector_code) is None:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在：{collector_code}")
    released = await settings.release_login_hold(session, collector_code)
    return LoginHoldReleaseOut(collector_code=collector_code, released=released)
