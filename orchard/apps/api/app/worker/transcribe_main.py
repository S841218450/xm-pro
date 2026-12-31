"""transcribe-worker 进程入口：只消费 job_run.type=transcribe，并发 1。"""

from __future__ import annotations

import asyncio
import os

from loguru import logger

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.redis import close_redis
from app.db.engine import engine
from app.db.session import session_factory
from app.modules.decision.constants import TRANSCRIBE_TYPE
from app.modules.decision.transcription.worker import make_transcribe_handler
from app.worker.consumer import ConsumerConfig, JobConsumer

WORKER_ID = os.environ.get("ORCHARD_TRANSCRIBE_WORKER_ID", "transcribe-worker-1")


def build_consumer() -> JobConsumer:
    """装配 transcribe-worker：只注册 transcribe handler。"""
    config = ConsumerConfig(
        worker_id=WORKER_ID, max_concurrent=1, types=(TRANSCRIBE_TYPE,)
    )
    return JobConsumer(
        session_factory=session_factory,
        config=config,
        handlers={TRANSCRIBE_TYPE: make_transcribe_handler(session_factory)},
    )


async def main() -> None:
    setup_logging(level=settings.log_level, log_to_file=settings.log_to_file)
    logger.bind(component="transcribe-worker").info("transcribe-worker 启动 id={}", WORKER_ID)
    try:
        await build_consumer().run_forever()
    finally:
        await close_redis()
        await engine.dispose()
        logger.bind(component="transcribe-worker").info("transcribe-worker 已退出")


if __name__ == "__main__":
    asyncio.run(main())
