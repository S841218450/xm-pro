"""调度器生命周期与注册：惰性创建、可启停、tick 注册幂等。"""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.scheduler import (
    get_scheduler,
    reload_schedule,
    shutdown_scheduler,
    start_scheduler,
)

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_scheduler_lifecycle() -> None:
    shutdown_scheduler()
    start_scheduler()

    assert get_scheduler().running is True

    shutdown_scheduler()
    assert get_scheduler().running is False


async def test_start_is_idempotent() -> None:
    shutdown_scheduler()
    start_scheduler()
    start_scheduler()

    assert get_scheduler().running is True
    shutdown_scheduler()


async def test_reload_registers_ticks_once(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    """重复 reload 不重复注册：采集、保留清理、媒体清理各一个（replace_existing）。"""
    shutdown_scheduler()
    start_scheduler()
    try:
        first = await reload_schedule(factory, InMemoryCooldownStore())
        second = await reload_schedule(factory, InMemoryCooldownStore())

        assert first == second == 3
        assert {job.id for job in get_scheduler().get_jobs()} == {
            "collect_tick",
            "retention_tick",
            "media_cleanup_tick",
        }
    finally:
        shutdown_scheduler()
