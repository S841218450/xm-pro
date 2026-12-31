"""C3 失败分类与 blocked_login 持久 hold：登录失效转人工、解除后恢复、普通限流仍走冷却。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.modules.decision.execution.http_fetcher import FetchBlocked
from app.modules.decision.jobs import CollectDeps, make_collect_handler
from app.modules.decision.models import CollectPlan, CollectSubtask
from app.modules.decision.ops import settings
from app.modules.decision.pipeline import ParsedItem
from app.modules.system import queue
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 31, 6, 0, tzinfo=UTC)


class OkFetcher:
    async def fetch(self, target: Any) -> str:
        return target.url


class LoginBlockedFetcher:
    async def fetch(self, target: Any) -> str:
        raise FetchBlocked("目标站拒绝：401", status=401)


class RateLimitedFetcher:
    async def fetch(self, target: Any) -> str:
        raise FetchBlocked("目标站拒绝：429", status=429)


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


async def _prepare(factory: async_sessionmaker[AsyncSession]) -> tuple[str, str]:
    async with factory() as session:
        plan = CollectPlan(name="计划", mode="backfill")
        session.add(plan)
        await session.flush()
        subtask = CollectSubtask(
            plan_id=plan.id,
            collector_code="gx_gov",
            collector_type="http_list",
            risk_level="medium",
            keywords=["补贴"],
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


def _handler(factory, fetcher, cooldown):  # type: ignore[no-untyped-def]
    return make_collect_handler(
        factory,
        CollectDeps(
            fetcher=fetcher,
            parser=StubParser(),
            sleep=lambda _s: _noop(),
            cooldown=cooldown,
        ),
    )


async def _run(factory, fetcher=None, cooldown=None):  # type: ignore[no-untyped-def]
    run_id, subtask_id = await _prepare(factory)
    store = cooldown or InMemoryCooldownStore()
    handler = _handler(factory, fetcher or OkFetcher(), store)
    await handler(
        JobRun(
            id=run_id,
            type="collect",
            payload={"subtask_id": subtask_id},
            attempts=1,
            scope_key="gx_gov",
        )
    )
    return run_id, store


async def test_blocked_login_sets_hold_without_cooldown(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, cooldown = await _run(factory, LoginBlockedFetcher())

    async with factory() as session:
        run = await session.get(JobRun, run_id)
        holds = await settings.login_holds(session)
    assert run is not None
    assert run.status == "failed"
    assert run.error is not None and run.error.startswith("blocked:")
    assert (run.stats or {}).get("failure_kind") == "blocked_login"
    assert holds == {"gx_gov": "blocked_login"}
    assert await cooldown.active("gx_gov") is False


async def test_rate_limited_still_uses_cooldown_and_records_kind(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, cooldown = await _run(factory, RateLimitedFetcher())

    async with factory() as session:
        run = await session.get(JobRun, run_id)
        holds = await settings.login_holds(session)
    assert run is not None and run.status == "failed"
    assert (run.stats or {}).get("failure_kind") == "rate_limited"
    assert holds == {}
    assert await cooldown.active("gx_gov") is True


async def test_claimed_run_is_canceled_while_login_held(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    async with factory() as session:
        await settings.add_login_hold(session, "gx_gov", "blocked_login")
        await session.commit()

    run_id, cooldown = await _run(factory)

    async with factory() as session:
        run = await session.get(JobRun, run_id)
    assert run is not None
    assert run.status == "canceled"
    assert await cooldown.active("gx_gov") is False


async def test_release_login_hold_is_idempotent_and_restores_run(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    async with factory() as session:
        await settings.add_login_hold(session, "gx_gov", "blocked_login")
        assert await settings.release_login_hold(session, "gx_gov") is True
        assert await settings.release_login_hold(session, "gx_gov") is False
        await session.commit()

    run_id, _ = await _run(factory)

    async with factory() as session:
        run = await session.get(JobRun, run_id)
        assert await settings.login_holds(session) == {}
    assert run is not None and run.status == "succeeded"
