"""采集调度测试：窗口判定、跳过概率、当日幂等、冷却跳过。"""

from collections.abc import AsyncIterator
from datetime import datetime
from random import Random
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.modules.decision.models import CollectPlan, CollectSubtask
from app.modules.decision.ops import schedule
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio
TZ = ZoneInfo("Asia/Shanghai")
NOON = datetime(2026, 12, 11, 12, 0, tzinfo=TZ)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


async def _plan(
    session: AsyncSession,
    *,
    window_from: str = "04:00",
    window_to: str = "07:00",
    skip_probability: int = 0,
    collector: str = "gx_gov",
) -> CollectPlan:
    plan = CollectPlan(
        name=f"计划-{window_from}",
        mode="continuous",
        window_from=window_from,
        window_to=window_to,
        skip_probability=skip_probability,
        enabled=True,
    )
    session.add(plan)
    await session.flush()
    session.add(
        CollectSubtask(
            plan_id=plan.id,
            collector_code=collector,
            collector_type="http_list",
            risk_level="low",
            keywords=["补贴"],
            params={},
            fields=["title", "source_url"],
        )
    )
    await session.flush()
    return plan


def test_window_bounds() -> None:
    assert schedule.in_window(datetime(2026, 12, 11, 5, 0, tzinfo=TZ), "04:00", "07:00")
    assert not schedule.in_window(datetime(2026, 12, 11, 8, 0, tzinfo=TZ), "04:00", "07:00")
    # 跨零点窗口
    assert schedule.in_window(datetime(2026, 12, 11, 23, 30, tzinfo=TZ), "23:00", "01:00")
    assert schedule.in_window(datetime(2026, 12, 11, 0, 30, tzinfo=TZ), "23:00", "01:00")
    assert not schedule.in_window(datetime(2026, 12, 11, 12, 0, tzinfo=TZ), "23:00", "01:00")


def test_skip_probability_extremes() -> None:
    rng = Random(0)
    assert not schedule.should_skip(0, rng)
    assert schedule.should_skip(100, rng)


async def test_outside_window_enqueues_nothing(session: AsyncSession) -> None:
    await _plan(session)
    cooldown = InMemoryCooldownStore()

    created = await schedule.enqueue_due_plans(session, cooldown=cooldown, now=NOON)

    assert created == []
    assert await session.scalar(select(func.count()).select_from(JobRun)) == 0


async def test_inside_window_enqueues_once_per_day(session: AsyncSession) -> None:
    await _plan(session)
    cooldown = InMemoryCooldownStore()
    inside = datetime(2026, 12, 11, 5, 0, tzinfo=TZ)

    first = await schedule.enqueue_due_plans(session, cooldown=cooldown, now=inside)
    second = await schedule.enqueue_due_plans(session, cooldown=cooldown, now=inside)
    next_day = await schedule.enqueue_due_plans(
        session, cooldown=cooldown, now=datetime(2026, 12, 12, 5, 0, tzinfo=TZ)
    )

    assert len(first) == 1
    assert second == []  # 同一天幂等键挡住
    assert len(next_day) == 1  # 第二天可以再入队


async def test_cooldown_blocks_enqueue(session: AsyncSession) -> None:
    await _plan(session)
    cooldown = InMemoryCooldownStore()
    await cooldown.set("gx_gov", 600)

    created = await schedule.enqueue_due_plans(
        session, cooldown=cooldown, now=datetime(2026, 12, 11, 5, 0, tzinfo=TZ)
    )

    assert created == []


async def test_skip_probability_blocks_plan(session: AsyncSession) -> None:
    await _plan(session, skip_probability=100)

    created = await schedule.enqueue_due_plans(
        session,
        cooldown=InMemoryCooldownStore(),
        now=datetime(2026, 12, 11, 5, 0, tzinfo=TZ),
    )

    assert created == []


async def test_disabled_plan_is_ignored(session: AsyncSession) -> None:
    plan = await _plan(session)
    plan.enabled = False
    await session.flush()

    created = await schedule.enqueue_due_plans(
        session,
        cooldown=InMemoryCooldownStore(),
        now=datetime(2026, 12, 11, 5, 0, tzinfo=TZ),
    )

    assert created == []
