"""消费循环测试：领取执行、空队列、长任务续租、无处理器兜底、常驻循环。"""

import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.system import queue
from app.modules.system.models import JobRun
from app.worker.consumer import ConsumerConfig, JobConsumer

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


def _config(**overrides: object) -> ConsumerConfig:
    base: dict[str, object] = {
        "worker_id": "w-test",
        "max_concurrent": 2,
        "poll_interval_seconds": 0.01,
        "lease_seconds": 60,
        "renew_interval_seconds": 30.0,
        "types": ("collect",),
    }
    base.update(overrides)
    return ConsumerConfig(**base)  # type: ignore[arg-type]


async def test_run_once_executes_handler(factory: async_sessionmaker[AsyncSession]) -> None:
    seen: list[str] = []

    async def handler(run: JobRun) -> None:
        seen.append(run.id)
        async with factory() as session:
            await queue.finish(session, run.id, stats={"fetched": 1})
            await session.commit()

    async with factory() as session:
        await queue.enqueue(session, type_="collect", payload={"k": 1})
        await session.commit()

    consumer = JobConsumer(factory, _config(), {"collect": handler})
    assert await consumer.run_once() is True

    async with factory() as session:
        status = await session.scalar(select(JobRun.status))
        stages = list(
            (await session.scalars(select(JobRun.id).where(JobRun.status == "succeeded"))).all()
        )
    assert len(seen) == 1
    assert status == "succeeded"
    assert stages == seen


async def test_run_once_returns_false_when_empty(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    consumer = JobConsumer(factory, _config(), {})

    assert await consumer.run_once() is False


async def test_long_task_keeps_renewing_lease(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    leases: list[str] = []

    async def handler(run: JobRun) -> None:
        async with factory() as session:
            first = await session.scalar(
                select(JobRun.lease_expires_at).where(JobRun.id == run.id)
            )
            leases.append(str(first))
            await asyncio.sleep(0.12)
            second = await session.scalar(
                select(JobRun.lease_expires_at).where(JobRun.id == run.id)
            )
            leases.append(str(second))
            await queue.finish(session, run.id)
            await session.commit()

    async with factory() as session:
        await queue.enqueue(session, type_="collect")
        await session.commit()

    consumer = JobConsumer(factory, _config(renew_interval_seconds=0.02), {"collect": handler})
    await consumer.run_once()

    assert len(leases) == 2
    assert leases[1] > leases[0]  # 租约被续期


async def test_unknown_type_marks_failed(factory: async_sessionmaker[AsyncSession]) -> None:
    async with factory() as session:
        await queue.enqueue(session, type_="collect")
        await session.commit()

    consumer = JobConsumer(factory, _config(), {})  # 不注册处理器
    await consumer.run_once()

    async with factory() as session:
        status = await session.scalar(select(JobRun.status))
        error = await session.scalar(select(JobRun.error))
    assert status == "failed"
    assert error == "无处理器:collect"


async def test_run_forever_processes_then_stops(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    done = asyncio.Event()

    async def handler(run: JobRun) -> None:
        async with factory() as session:
            await queue.finish(session, run.id)
            await session.commit()
        done.set()

    async with factory() as session:
        await queue.enqueue(session, type_="collect")
        await session.commit()

    consumer = JobConsumer(factory, _config(), {"collect": handler})
    stop = asyncio.Event()
    task = asyncio.create_task(consumer.run_forever(stop))
    await asyncio.wait_for(done.wait(), timeout=2)
    stop.set()
    await asyncio.wait_for(task, timeout=2)

    assert done.is_set()


async def test_claim_one_respects_single_type_filter(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    """types=("transcribe",) 的 consumer 不得领取 collect 任务。"""
    async with factory() as session:
        await queue.enqueue(session, type_="collect", payload={"k": 1})
        transcribe = await queue.enqueue(session, type_="transcribe", payload={"k": 2})
        await session.commit()

    seen: list[str] = []

    async def handler(run: JobRun) -> None:
        seen.append(run.id)
        async with factory() as session:
            await queue.finish(session, run.id)
            await session.commit()

    consumer = JobConsumer(
        factory, _config(types=("transcribe",), max_concurrent=1), {"transcribe": handler}
    )
    semaphore = asyncio.Semaphore(1)
    assert await consumer._claim_one(semaphore) is True
    for _ in range(100):
        if seen:
            break
        await asyncio.sleep(0.01)

    assert seen == [transcribe.id]
    async with factory() as session:
        remaining = list((await session.scalars(
            select(JobRun.id).where(JobRun.status == "pending")
        )).all())
    assert len(remaining) == 1  # collect 任务仍留在队列
