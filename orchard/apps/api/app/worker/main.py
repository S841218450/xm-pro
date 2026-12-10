"""ARQ worker：default 队列的进程入口（含自己的 DB/Redis/调度器生命周期）。

队列口径：default（并发 2）+ APScheduler 同进程只入队不执行；
业务任务接入后在 functions 注册，并在 startup 里复用本进程的会话工厂。
"""

from typing import Any

from arq.connections import RedisSettings
from loguru import logger

from app.core.config import settings
from app.core.redis import close_redis
from app.db.engine import engine
from app.db.session import session_factory
from app.scheduler import reload_schedule, shutdown_scheduler, start_scheduler


async def startup(ctx: dict[str, Any]) -> None:
    """worker 启动：调度器 + 会话工厂进 ctx（任务函数不要自己建连接）。"""
    start_scheduler()
    await reload_schedule()
    ctx["session_factory"] = session_factory
    logger.bind(component="worker").info("worker 已启动")


async def shutdown(ctx: dict[str, Any]) -> None:
    """worker 退出：停调度器、释放 Redis 连接池与数据库连接。"""
    shutdown_scheduler()
    await close_redis()
    await engine.dispose()
    logger.bind(component="worker").info("worker 已停止")


async def noop(ctx: dict[str, Any]) -> None:
    """占位任务：用于验证队列链路可用。"""
    return None


class WorkerSettings:
    """ARQ 配置：队列并发 2、超时 300 秒、结果保留 1 小时。"""

    functions = [noop]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 2
    job_timeout = 300
    keep_result = 3600
