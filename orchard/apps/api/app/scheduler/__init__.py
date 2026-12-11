"""APScheduler：随 worker 同进程，只入队不执行（架构原则：调度不执行业务）。

生命周期约定（对齐后端规范 1.4：不在模块 import 时做有副作用的全局操作）：
- 调度器惰性创建，`start_scheduler()` 才真正启动；
- `reload_schedule()` 从 DB 重建任务，当前无调度表，返回 0 并记日志（不假装成功）；
- `shutdown_scheduler()` 停表并释放单例。
"""

from collections.abc import Awaitable, Callable
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    """取当前进程的调度器（首次调用时创建，不启动）。"""
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler()
    return _scheduler


def start_scheduler() -> None:
    """启动调度器（幂等）。"""
    scheduler = get_scheduler()
    if scheduler.running:
        return
    scheduler.start()
    logger.bind(component="scheduler").info("调度器已启动")


def shutdown_scheduler() -> None:
    """停止调度器并释放单例（worker 退出时调用）。"""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.bind(component="scheduler").info("调度器已停止")
    _scheduler = None


async def reload_schedule(
    session_factory: async_sessionmaker[AsyncSession],
    cooldown: Any | None = None,
) -> int:
    """注册采集调度 tick（幂等），返回注册的任务数。

    只做「到点入队」，不执行采集；具体到期判定在 `decision.ops.schedule` 里，
    这样调度逻辑可以被单测直接调用，不需要跑 APScheduler。
    """
    from app.core.config import settings
    from app.modules.decision.cooldown import get_cooldown_store
    from app.modules.decision.ops.maintenance import build_retention_tick
    from app.modules.decision.ops.schedule import build_tick

    tick: Callable[[], Awaitable[None]] = build_tick(
        session_factory, cooldown or get_cooldown_store()
    )
    scheduler = get_scheduler()
    scheduler.add_job(
        tick,
        trigger="interval",
        seconds=settings.scheduler_tick_seconds,
        id="collect_tick",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    # 每日 03:30 清理过期 raw 与失败快照（保留期见 settings.collect_raw_retention_days）
    scheduler.add_job(
        build_retention_tick(session_factory),
        trigger="cron",
        hour=3,
        minute=30,
        id="retention_tick",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    count = len(scheduler.get_jobs())
    logger.bind(component="scheduler").info("调度重建完成，任务数={}", count)
    return count
