"""APScheduler：随 worker 同进程，只入队不执行。

启动时从表重建定时任务；业务表落地前先留入口。
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler

_scheduler = AsyncIOScheduler()


def start_scheduler() -> None:
    """业务定时任务落地后从 DB 构建 job。"""
    if not _scheduler.running:
        _scheduler.start()


def reload_schedule() -> None:
    """表变更后刷新 job；scheduler 无内存依赖状态，重启也能自动重建。"""
    return None
