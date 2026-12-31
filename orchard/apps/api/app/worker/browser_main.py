"""browser-worker 进程入口：只消费 collect_browser 任务，Playwright 并发 1。

与 worker 共用同一镜像/队列/管线，不启动 scheduler（调度仍只在 worker 里）。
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
from app.modules.decision.constants import BROWSER_COLLECT_TYPE
from app.modules.decision.cooldown import get_cooldown_store
from app.modules.decision.execution.browser_fetcher import BrowserFetcher
from app.modules.decision.execution.js_parser import NodeParser
from app.modules.decision.jobs import CollectDeps, make_collect_handler
from app.worker.consumer import ConsumerConfig, JobConsumer

WORKER_ID = os.environ.get("ORCHARD_BROWSER_WORKER_ID", "browser-worker-1")


def build_consumer() -> JobConsumer:
    """装配 browser-worker：Playwright fetcher + Node 解析 + Redis 冷却。"""
    deps = CollectDeps(
        fetcher=BrowserFetcher(),
        parser=NodeParser(),
        sleep=asyncio.sleep,
        cooldown=get_cooldown_store(),
    )
    config = ConsumerConfig(
        worker_id=WORKER_ID, max_concurrent=1, types=(BROWSER_COLLECT_TYPE,)
    )
    return JobConsumer(
        session_factory=session_factory,
        config=config,
        handlers={BROWSER_COLLECT_TYPE: make_collect_handler(session_factory, deps)},
    )


async def main() -> None:
    setup_logging(level=settings.log_level, log_to_file=settings.log_to_file)
    logger.bind(component="browser-worker").info("browser-worker 启动 id={}", WORKER_ID)
    try:
        await build_consumer().run_forever()
    finally:
        await close_redis()
        await engine.dispose()
        logger.bind(component="browser-worker").info("browser-worker 已退出")


if __name__ == "__main__":
    asyncio.run(main())
