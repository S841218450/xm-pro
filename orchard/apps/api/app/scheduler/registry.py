"""调度任务注册表：采集 tick、采集保留清理与媒体清理统一在此登记。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@dataclass(frozen=True)
class ScheduleJob:
    """一条调度登记：任务 id、协程工厂与触发器参数。"""

    id: str
    func: Callable[[], Awaitable[None]]
    trigger: str
    options: dict[str, Any]


def build_jobs(
    session_factory: async_sessionmaker[AsyncSession],
    cooldown: Any | None = None,
) -> list[ScheduleJob]:
    """组装全部周期任务（只入队/清理，不执行业务）。"""
    from app.core.config import settings
    from app.modules.decision.cooldown import get_cooldown_store
    from app.modules.decision.ops.maintenance import build_retention_tick
    from app.modules.decision.ops.schedule import build_tick
    from app.modules.media.cleanup import build_media_cleanup_tick

    tick = build_tick(session_factory, cooldown or get_cooldown_store())
    return [
        ScheduleJob(
            "collect_tick",
            tick,
            "interval",
            {"seconds": settings.scheduler_tick_seconds},
        ),
        ScheduleJob("retention_tick", build_retention_tick(session_factory), "cron", {
            "hour": 3,
            "minute": 30,
        }),
        ScheduleJob("media_cleanup_tick", build_media_cleanup_tick(session_factory), "cron", {
            "hour": 4,
            "minute": 10,
        }),
    ]
