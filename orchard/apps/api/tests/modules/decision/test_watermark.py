"""C9 增量时间窗：三级回退 + overlap 24h。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.execution.watermark import (
    OVERLAP_HOURS,
    RECENT_DAYS,
    in_window,
    resolve_cutoff,
)
from app.modules.decision.models import CollectBaseItem, CollectPlan, CollectSubtask
from app.modules.system import queue

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 31, 0, 0, tzinfo=UTC)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


async def _subtask(session: AsyncSession) -> CollectSubtask:
    plan = CollectPlan(name="wm", mode="backfill")
    session.add(plan)
    await session.flush()
    subtask = CollectSubtask(
        plan_id=plan.id,
        collector_code="bilibili_search",
        collector_type="http_search",
        risk_level="low",
        keywords=["x"],
        params={},
        fields=["title"],
    )
    session.add(subtask)
    await session.flush()
    return subtask


async def test_fallback_to_recent_days(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    cutoff = await resolve_cutoff(session, subtask, now=NOW)
    assert cutoff == NOW - timedelta(days=RECENT_DAYS, hours=OVERLAP_HOURS)


async def test_latest_record_time_wins(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    published = NOW - timedelta(days=5)
    session.add(
        CollectBaseItem(
            subtask_id=subtask.id,
            fingerprint="fp",
            title="t",
            published_at=published,
            source_url="http://x",
            first_seen_at=NOW,
            last_seen_at=NOW,
        )
    )
    await session.flush()
    cutoff = await resolve_cutoff(session, subtask, now=NOW)
    assert cutoff == published - timedelta(hours=OVERLAP_HOURS)


async def test_last_productive_run_second_fallback(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    run = await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
    run.stats = {"new": 3}
    run.finished_at = NOW - timedelta(days=1)
    await session.flush()
    cutoff = await resolve_cutoff(session, subtask, now=NOW)
    assert cutoff == NOW - timedelta(days=1, hours=OVERLAP_HOURS)


def test_in_window_keeps_boundary_and_undated() -> None:
    cutoff = NOW - timedelta(hours=OVERLAP_HOURS)
    assert in_window(cutoff, cutoff) is True
    assert in_window(cutoff - timedelta(seconds=1), cutoff) is False
    assert in_window(None, cutoff) is True
