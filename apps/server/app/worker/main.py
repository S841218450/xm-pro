"""ARQ worker：default 队列（B0 空任务占位）。

队列口径：docs/decisions/2026-11-27-技术选型补充 §4.2——
default（并发 2，比价/清理/对账）+ APScheduler 同进程只入队；
browser（B2）、agent（B3）各自独立 worker 容器。
"""

from typing import Any


async def startup(ctx: dict[str, Any]) -> None:
    """B0 占位：任务接入后在此建 DB/Redis 连接。"""
    return None


async def shutdown(ctx: dict[str, Any]) -> None:
    return None


async def noop(ctx: dict[str, Any]) -> None:
    return None


class WorkerSettings:
    functions = [noop]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 2  # default 队列并发口径
    job_timeout = 300
    keep_result = 3600
    # 任务事实源在 PG job_run；_job_id 用 job_run.id，重复入队自动折叠（B1 落地）
