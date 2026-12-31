"""worker 进程入口：PG 队列消费循环 + 调度器 + 进程生命周期。

启动顺序：日志 → 调度器（只入队）→ 消费循环；退出顺序：停调度器 → 关 Redis → 关连接池。
"""

from __future__ import annotations

import asyncio
import os

from loguru import logger

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.redis import close_redis
from app.db.engine import engine
from app.db.session import session_factory
from app.modules.decision.constants import COLLECT_TYPE
from app.modules.decision.cooldown import get_cooldown_store
from app.modules.decision.execution.http_fetcher import HttpxFetcher
from app.modules.decision.execution.js_parser import NodeParser
from app.modules.decision.jobs import CollectDeps, make_collect_handler
from app.scheduler import reload_schedule, shutdown_scheduler, start_scheduler
from app.worker.consumer import ConsumerConfig, JobConsumer

WORKER_ID = os.environ.get("ORCHARD_WORKER_ID", "worker-1")


def build_consumer() -> JobConsumer:
    """装配真实依赖：httpx 抓取 + Node 解析 + Redis 冷却。"""
    deps = CollectDeps(
        fetcher=HttpxFetcher(),
        parser=NodeParser(),
        sleep=asyncio.sleep,
        cooldown=get_cooldown_store(),
    )
    config = ConsumerConfig(worker_id=WORKER_ID, max_concurrent=2)
    return JobConsumer(
        session_factory=session_factory,
        config=config,
        handlers={COLLECT_TYPE: make_collect_handler(session_factory, deps)},
    )


async def main() -> None:
    setup_logging(level=settings.log_level, log_to_file=settings.log_to_file)
    start_scheduler()
    await reload_schedule(session_factory)
    logger.bind(component="worker").info("worker 启动 id={}", WORKER_ID)
    try:
        await build_consumer().run_forever()
    finally:
        shutdown_scheduler()
        await close_redis()
        await engine.dispose()
        logger.bind(component="worker").info("worker 已退出")


if __name__ == "__main__":
    asyncio.run(main())
