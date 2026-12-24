"""采集任务处理器测试：正常执行、被风控拒绝触发冷却、异常按退避重试。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.modules.decision.execution.http_fetcher import FetchBlocked
from app.modules.decision.jobs import CollectDeps, make_collect_handler
from app.modules.decision.models import CollectPlan, CollectSubtask
from app.modules.decision.pipeline import ParsedItem
from app.modules.system import queue
from app.modules.system.models import JobEvent, JobRun

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)


class OkFetcher:
    async def fetch(self, target: Any) -> str:
        return target.url


class BlockedFetcher:
    async def fetch(self, target: Any) -> str:
        raise FetchBlocked("目标站拒绝：429", status=429)


class BoomFetcher:
    async def fetch(self, target: Any) -> str:
        raise RuntimeError("网络炸了")


class BlockedWithRetryFetcher:
    async def fetch(self, target: Any) -> str:
        raise FetchBlocked("限流", status=429, retry_after=100_000)


class EmptyParser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return []


class StubParser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return [ParsedItem(source_url=url, title="关于农机购置补贴的通知", published_at=NOW)]


async def _noop() -> None:
    return None


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _prepare(
    factory: async_sessionmaker[AsyncSession],
    *,
    keywords: list[str] | None = None,
    risk_level: str = "medium",
) -> tuple[str, str]:
    async with factory() as session:
        plan = CollectPlan(name="计划", mode="backfill")
        session.add(plan)
        await session.flush()
        subtask = CollectSubtask(
            plan_id=plan.id,
            collector_code="gx_gov",
            collector_type="http_list",
            risk_level=risk_level,
            keywords=keywords or ["补贴"],
            params={"sites": ["http://a.gov.cn"]},
            fields=["title", "source_url"],
            max_pages_per_keyword=1,
        )
        session.add(subtask)
        await session.flush()
        await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
        run = await queue.claim(session, worker_id="w1")
        assert run is not None
        await session.commit()
        return run.id, subtask.id


async def test_handler_succeeds(factory: async_sessionmaker[AsyncSession]) -> None:
    run_id, subtask_id = await _prepare(factory)
    handler = make_collect_handler(
        factory,
        CollectDeps(
            fetcher=OkFetcher(),
            parser=StubParser(),
            sleep=lambda _s: _noop(),
            cooldown=InMemoryCooldownStore(),
        ),
    )

    await handler(JobRun(id=run_id, type="collect", payload={"subtask_id": subtask_id}, attempts=1))

    async with factory() as session:
        status = await session.scalar(select(JobRun.status).where(JobRun.id == run_id))
        stats = await session.scalar(select(JobRun.stats).where(JobRun.id == run_id))
    assert status == "succeeded"
    assert stats is not None and stats["fetched"] >= 1


async def test_blocked_sets_cooldown_and_no_retry(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, subtask_id = await _prepare(factory)
    cooldown = InMemoryCooldownStore()
    handler = make_collect_handler(
        factory,
        CollectDeps(
            fetcher=BlockedFetcher(),
            parser=StubParser(),
            sleep=lambda _s: _noop(),
            cooldown=cooldown,
        ),
    )

    await handler(JobRun(id=run_id, type="collect", payload={"subtask_id": subtask_id}, attempts=1))

    async with factory() as session:
        status = await session.scalar(select(JobRun.status).where(JobRun.id == run_id))
        error = await session.scalar(select(JobRun.error).where(JobRun.id == run_id))
    assert status == "failed"
    assert error is not None and error.startswith("blocked:")
    assert await cooldown.active("gx_gov") is True
    # medium 档冷却 6 小时
    assert 0 < await cooldown.ttl("gx_gov") <= 6 * 3600


async def test_error_retries_with_backoff(factory: async_sessionmaker[AsyncSession]) -> None:
    run_id, subtask_id = await _prepare(factory)
    handler = make_collect_handler(
        factory,
        CollectDeps(
            fetcher=BoomFetcher(),
            parser=StubParser(),
            sleep=lambda _s: _noop(),
            cooldown=InMemoryCooldownStore(),
        ),
    )

    await handler(JobRun(id=run_id, type="collect", payload={"subtask_id": subtask_id}, attempts=1))

    async with factory() as session:
        status = await session.scalar(select(JobRun.status).where(JobRun.id == run_id))
        error = await session.scalar(select(JobRun.error).where(JobRun.id == run_id))
    assert status == "pending"  # 未到重试上限，回队列
    assert error is not None and "网络炸了" in error


async def test_missing_subtask_fails_fast(factory: async_sessionmaker[AsyncSession]) -> None:
    async with factory() as session:
        await queue.enqueue(session, type_="collect", payload={"subtask_id": "not-exists"})
        run = await queue.claim(session, worker_id="w1")
        assert run is not None
        await session.commit()

    handler = make_collect_handler(
        factory,
        CollectDeps(
            fetcher=OkFetcher(),
            parser=StubParser(),
            sleep=lambda _s: _noop(),
            cooldown=InMemoryCooldownStore(),
        ),
    )
    await handler(JobRun(id=run.id, type="collect", payload={"subtask_id": "not-exists"}))

    async with factory() as session:
        status = await session.scalar(select(JobRun.status).where(JobRun.id == run.id))
    assert status == "failed"


async def _run_job(factory, run_id, subtask_id, fetcher, parser, cooldown):  # type: ignore[no-untyped-def]
    handler = make_collect_handler(
        factory,
        CollectDeps(
            fetcher=fetcher,
            parser=parser,
            sleep=lambda _s: _noop(),
            cooldown=cooldown,
        ),
    )
    await handler(
        JobRun(id=run_id, type="collect", payload={"subtask_id": subtask_id}, attempts=1)
    )


async def _stages(factory, run_id):  # type: ignore[no-untyped-def]
    async with factory() as session:
        return list(
            (
                await session.scalars(
                    select(JobEvent.stage).where(JobEvent.run_id == run_id).order_by(JobEvent.seq)
                )
            ).all()
        )


async def test_blocked_escalates_on_repeat(factory: async_sessionmaker[AsyncSession]) -> None:
    """24h 内第二次被封 → 冷却翻倍（medium: 6h → 12h）。"""
    cooldown = InMemoryCooldownStore()

    first_id, first_sub = await _prepare(factory)
    await _run_job(factory, first_id, first_sub, BlockedFetcher(), StubParser(), cooldown)
    first_ttl = await cooldown.ttl("gx_gov")

    second_id, second_sub = await _prepare(factory)
    await _run_job(factory, second_id, second_sub, BlockedFetcher(), StubParser(), cooldown)
    second_ttl = await cooldown.ttl("gx_gov")

    assert first_ttl == 6 * 3600
    assert second_ttl == 12 * 3600


async def test_blocked_respects_retry_after(factory: async_sessionmaker[AsyncSession]) -> None:
    """站点给出的 Retry-After 比档位更长时以站点为准。"""
    cooldown = InMemoryCooldownStore()
    run_id, subtask_id = await _prepare(factory)

    await _run_job(factory, run_id, subtask_id, BlockedWithRetryFetcher(), StubParser(), cooldown)

    assert await cooldown.ttl("gx_gov") == 100_000


async def test_empty_result_first_time_warns_only(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    cooldown = InMemoryCooldownStore()
    run_id, subtask_id = await _prepare(factory)

    await _run_job(factory, run_id, subtask_id, OkFetcher(), EmptyParser(), cooldown)

    stages = await _stages(factory, run_id)
    assert "empty_result" in stages
    assert "circuit_open" not in stages
    assert await cooldown.active("gx_gov") is False


async def test_empty_result_twice_opens_circuit(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    """连续两轮 0 条 → 熔断 48h，防止"每天抓空"的死循环。"""
    cooldown = InMemoryCooldownStore()
    first_id, first_sub = await _prepare(factory)
    await _run_job(factory, first_id, first_sub, OkFetcher(), EmptyParser(), cooldown)

    second_id, second_sub = await _prepare(factory)
    await _run_job(factory, second_id, second_sub, OkFetcher(), EmptyParser(), cooldown)

    stages = await _stages(factory, second_id)
    assert "circuit_open" in stages
    assert await cooldown.ttl("gx_gov") == 48 * 3600


async def test_success_resets_empty_streak(factory: async_sessionmaker[AsyncSession]) -> None:
    cooldown = InMemoryCooldownStore()
    empty_id, empty_sub = await _prepare(factory)
    await _run_job(factory, empty_id, empty_sub, OkFetcher(), EmptyParser(), cooldown)

    ok_id, ok_sub = await _prepare(factory)
    await _run_job(factory, ok_id, ok_sub, OkFetcher(), StubParser(), cooldown)

    again_id, again_sub = await _prepare(factory)
    await _run_job(factory, again_id, again_sub, OkFetcher(), EmptyParser(), cooldown)

    stages = await _stages(factory, again_id)
    assert "empty_result" in stages  # 计数从 1 重新开始，不熔断
    assert await cooldown.active("gx_gov") is False
