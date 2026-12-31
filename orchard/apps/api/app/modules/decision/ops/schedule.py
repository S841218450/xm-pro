"""采集调度：把「到期计划」翻译成队列行（只入队，不执行）。

口径（采集链路决策 §3/§5）：
- 每个启用计划在**窗口内**才入队；窗口按本地时区（默认 Asia/Shanghai）比较；
- `skip_probability` 是当日跳过概率（0–100），用于给高频站点降噪；
- 幂等键 `collect:{subtask_id}:{date}` 保证**一个子任务一天只入队一次**（调度抖动/重启都安全）；
- 平台冷却中直接跳过（手动触发同理，不绕冷却）；
- tick 先抢 Redis 分布式锁（决策 2026-12-14 §2.8）：多实例部署时不重复扫描；
  **fail-open**——Redis 异常放行，单实例下 DB 唯一键本就兜底。
"""

from __future__ import annotations

import random
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import get_redis
from app.modules.system import queue

from ..constants import collect_job_type
from ..cooldown import CooldownStore
from ..models import CollectPlan
from ..repo import list_subtasks
from .settings import get_setting

SCHEDULER_TZ = ZoneInfo("Asia/Shanghai")
TICK_LOCK_KEY = "orchard:lock:scheduler:tick"


def parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def in_window(now: datetime, window_from: str, window_to: str) -> bool:
    """是否落在采集窗口内；支持跨零点窗口（如 23:00–01:00）。"""
    start, end = parse_hhmm(window_from), parse_hhmm(window_to)
    current = now.timetz().replace(tzinfo=None)
    if start <= end:
        return start <= current <= end
    return current >= start or current <= end


def should_skip(skip_probability: int, rng: random.Random) -> bool:
    """按百分比概率跳过本次（0=必跑，100=必跳）。"""
    return rng.randint(1, 100) <= skip_probability


async def enqueue_due_plans(
    session: AsyncSession,
    *,
    cooldown: CooldownStore,
    now: datetime | None = None,
    rng: random.Random | None = None,
) -> list[str]:
    """扫描启用计划，把窗口内到期的子任务入队；返回新建的 run id 列表。"""
    current = (now or datetime.now(SCHEDULER_TZ)).astimezone(SCHEDULER_TZ)
    today: date = current.date()
    randomizer = rng or random.Random()
    setting = await get_setting(session)
    if not setting.enabled:
        return []  # 一键关停：调度只入队，关停后不再产生新任务

    plans = list(
        (await session.scalars(select(CollectPlan).where(CollectPlan.enabled.is_(True)))).all()
    )
    created: list[str] = []
    for plan in plans:
        if not in_window(current, plan.window_from, plan.window_to):
            continue
        for subtask in await list_subtasks(session, plan.id):
            if not subtask.enabled:
                continue
            if subtask.collector_code in setting.disabled_collectors:
                continue
            if subtask.collector_code in (setting.login_holds or {}):
                continue  # 登录失效待人工处理：解除前不自动入队
            if should_skip(plan.skip_probability, randomizer):
                continue
            if await cooldown.active(subtask.collector_code):
                continue
            dedupe_key = f"collect:{subtask.id}:{today.isoformat()}"
            try:
                async with session.begin_nested():
                    run = await queue.enqueue(
                        session,
                        type_=collect_job_type(subtask.collector_type),
                        payload={"subtask_id": subtask.id, "batch": today.isoformat()},
                        scope_key=subtask.collector_code,
                        dedupe_key=dedupe_key,
                    )
                created.append(run.id)
            except IntegrityError:
                continue  # 当天已入队
    return created


async def _acquire_tick_lock() -> bool:
    """SET NX PX 抢 tick 锁；锁 TTL = tick 间隔 × 0.8，防上一轮未释放。

    Redis 异常时放行（fail-open）：锁只防多实例重复扫描，入队幂等由
    `dedupe_key` 唯一键保证。
    """
    ttl_ms = int(settings.scheduler_tick_seconds * 0.8 * 1000)
    try:
        acquired = await get_redis().set(TICK_LOCK_KEY, "1", nx=True, px=ttl_ms)
    except Exception:
        return True
    return bool(acquired)


def build_tick(session_factory: Any, cooldown: CooldownStore) -> Any:
    """构造 APScheduler 任务：每 tick 扫描一次到期计划。"""

    async def tick() -> None:
        if not await _acquire_tick_lock():
            return  # 另一实例正在扫描本轮
        async with session_factory() as session:
            created = await enqueue_due_plans(session, cooldown=cooldown)
            await session.commit()
            if created:
                from loguru import logger

                logger.bind(component="scheduler").info("采集入队 {} 条：{}", len(created), created)

    return tick
