"""ARQ worker：default 队列（任务占位）。

队列口径：default（并发 2）+ APScheduler 同进程只入队不执行；
业务任务接入后在 functions 注册，startup 中建 DB/Redis 连接。
"""

from typing import Any


async def startup(ctx: dict[str, Any]) -> None:
    """占位：任务接入后在此建 DB/Redis 连接。"""
    return None


async def shutdown(ctx: dict[str, Any]) -> None:
    return None


async def noop(ctx: dict[str, Any]) -> None:
    return None


class WorkerSettings:
    functions = [noop]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 2
    job_timeout = 300
    keep_result = 3600
