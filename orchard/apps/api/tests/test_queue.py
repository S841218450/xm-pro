"""PG 队列表测试：领取、平台内串行、并发上限、续租、回收、退避。

用内存 SQLite 跑状态机（UPDATE ... RETURNING 自 3.35 起支持），不依赖 PG。
"""

from collections.abc import AsyncIterator
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  注册全部模型
from app.core.utils import utc_now
from app.db.base import Base
from app.modules.system import queue
from app.modules.system.models import JOB_FAILED, JOB_PENDING, JOB_RUNNING, JobEvent, JobRun

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


async def _status(session: AsyncSession, run_id: str) -> str:
    return (
        await session.scalar(select(JobRun.status).where(JobRun.id == run_id))
    ) or ""


async def test_claim_marks_running_and_counts_attempt(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect", scope_key="huinong")

    claimed = await queue.claim(session, worker_id="w1")

    assert claimed is not None
    assert claimed.id == run.id
    assert claimed.attempts == 1
    assert await _status(session, run.id) == JOB_RUNNING


async def test_same_scope_is_serialized(session: AsyncSession) -> None:
    await queue.enqueue(session, type_="collect", scope_key="huinong")
    await queue.enqueue(session, type_="collect", scope_key="huinong")

    first = await queue.claim(session, worker_id="w1")
    second = await queue.claim(session, worker_id="w1")

    assert first is not None
    assert second is None  # 同平台已有 running，串行


async def test_different_scopes_run_in_parallel(session: AsyncSession) -> None:
    await queue.enqueue(session, type_="collect", scope_key="huinong")
    await queue.enqueue(session, type_="collect", scope_key="gov")

    first = await queue.claim(session, worker_id="w1", max_concurrent=2)
    second = await queue.claim(session, worker_id="w1", max_concurrent=2)

    assert first is not None and second is not None
    assert {first.scope_key, second.scope_key} == {"huinong", "gov"}


async def test_global_concurrency_limit(session: AsyncSession) -> None:
    await queue.enqueue(session, type_="collect", scope_key="a")
    await queue.enqueue(session, type_="collect", scope_key="b")

    assert await queue.claim(session, worker_id="w1", max_concurrent=1) is not None
    assert await queue.claim(session, worker_id="w1", max_concurrent=1) is None


async def test_renew_only_by_owner(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect")
    await queue.claim(session, worker_id="w1")

    assert await queue.renew(session, run.id, "w1") is True
    assert await queue.renew(session, run.id, "w2") is False


async def test_reaper_returns_expired_lease_to_pending(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect")
    await queue.claim(session, worker_id="w1", lease_seconds=0)
    assert await _status(session, run.id) == JOB_RUNNING

    reaped = await queue.reap(session, now=utc_now() + timedelta(seconds=5))

    assert reaped == 1
    assert await _status(session, run.id) == JOB_PENDING
    attempts = await session.scalar(select(JobRun.attempts).where(JobRun.id == run.id))
    assert attempts == 1  # 重试计数保留，不会无限重来


async def test_fail_backs_off_then_exhausts(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect")
    await queue.claim(session, worker_id="w1")

    state = await queue.fail(session, run.id, "boom", retry_cap=2)
    assert state == JOB_PENDING
    run_after = await session.scalar(select(JobRun.run_after).where(JobRun.id == run.id))
    # SQLite 不保存时区，读回为 naive；PG 上为 aware，这里统一按 UTC naive 比较
    assert run_after.replace(tzinfo=None) > utc_now().replace(tzinfo=None)

    await queue.claim(session, worker_id="w1", now=utc_now() + timedelta(hours=2))
    state = await queue.fail(session, run.id, "boom again", retry_cap=2)
    assert state == JOB_FAILED
    assert await _status(session, run.id) == JOB_FAILED


async def test_dedupe_key_blocks_duplicate_enqueue(session: AsyncSession) -> None:
    await queue.enqueue(session, type_="collect", dedupe_key="collect:1:2026-12-10")

    with pytest.raises(IntegrityError):
        await queue.enqueue(session, type_="collect", dedupe_key="collect:1:2026-12-10")


async def test_events_are_sequenced(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect")

    await queue.add_event(session, run.id, "claim", "任务已领取")
    await queue.add_event(session, run.id, "fetch_page", "抓取第 1 页")

    seqs = list(
        (
            await session.scalars(
                select(JobEvent.seq).where(JobEvent.run_id == run.id).order_by(JobEvent.seq)
            )
        ).all()
    )
    assert seqs == [1, 2]
