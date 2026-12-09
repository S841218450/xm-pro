"""APScheduler：随 default worker 同进程，只入队不执行。

启动时从表重建 job（price_platform.schedule_cron 等）；B0 无业务表，先留入口。
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler

_scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    """B0 占位：业务表落地后（B1）从 DB 构建 job。"""
    if not _scheduler.running:
        _scheduler.start()


def reload_schedule() -> None:
    """表变更后刷新 job；scheduler 无内存依赖状态，重启也能自动重建。"""
    return None
