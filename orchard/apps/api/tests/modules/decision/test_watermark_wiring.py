"""C9 接线：continuous 计划启用增量时间窗过滤，backfill 不过滤。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision import pipeline
from app.modules.decision.collectors import (
    CollectorSpec,
    CollectorType,
    FetchTarget,
    PaginationKind,
    RiskLevel,
    TargetKind,
)
from app.modules.decision.models import CollectBaseItem, CollectPlan, CollectSubtask
from app.modules.decision.pipeline import ExecuteContext, ParsedItem
from app.modules.system import queue

pytestmark = pytest.mark.asyncio
NOW = datetime.now(UTC)


class _NoParams(BaseModel):
    pass


SPEC = CollectorSpec(
    code="fake_wm",
    name="wm",
    target_kind=TargetKind.NEWS,
    collector_type=CollectorType.HTTP_SEARCH,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=_NoParams,
    available_fields=["title", "source_url"],
    required_fields=["title", "source_url"],
    parser_key="fake_wm",
)


class _Collector:
    spec = SPEC

    async def build_targets(self, *, keyword: str, page_cursor: str, params: dict[str, Any]):
        if page_cursor != "1":
            return []
        return [FetchTarget(url="http://x/1")]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return False


class _Fetcher:
    async def fetch(self, target: FetchTarget) -> str:
        return target.url


class _Parser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        now = datetime.now(UTC)
        return [
            ParsedItem(
                source_url="http://x/old",
                title="很久以前的旧公告内容",
                published_at=now - timedelta(days=40),
            ),
            ParsedItem(
                source_url="http://x/new",
                title="最新的公告内容标题",
                published_at=now - timedelta(days=1),
            ),
        ]


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


async def _run(session: AsyncSession, mode: str) -> dict[str, Any]:
    plan = CollectPlan(name=f"wm-{mode}", mode=mode)
    session.add(plan)
    await session.flush()
    subtask = CollectSubtask(
        plan_id=plan.id,
        collector_code="fake_wm",
        collector_type="http_search",
        risk_level="low",
        keywords=["x"],
        params={},
        fields=["title", "source_url"],
        max_pages_per_keyword=1,
    )
    session.add(subtask)
    await session.flush()
    run = await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
    await queue.claim(session, worker_id="w1")

    async def noop(_seconds: float) -> None:
        return None

    ctx = ExecuteContext(fetcher=_Fetcher(), parser=_Parser(), sleep=noop)
    return await pipeline.execute_run(session, run, _Collector(), ctx)


async def test_continuous_plan_filters_old_items(session: AsyncSession) -> None:
    stats = await _run(session, "continuous")
    assert stats["watermark_filtered"] == 1
    assert stats["new"] == 1

    subtask = (await session.scalars(select(CollectSubtask))).one()
    assert subtask.watermark_from is not None and subtask.watermark_to is not None
    assert subtask.watermark_from <= subtask.watermark_to


async def test_backfill_plan_not_filtered(session: AsyncSession) -> None:
    stats = await _run(session, "backfill")
    assert stats["watermark_filtered"] == 0
    assert stats["new"] == 2
    subtask = (await session.scalars(select(CollectSubtask))).one()
    assert subtask.watermark_from is None and subtask.watermark_to is None


async def test_same_item_in_second_task_counts_global_duplicate(session: AsyncSession) -> None:
    """跨任务防重：任务 A 入库后，任务 B 的同指纹条目不得再插基底。"""
    first = await _run(session, "backfill")
    assert first["new"] == 2 and first["duplicate"] == 0

    second = await _run(session, "backfill")
    assert second["new"] == 0 and second["duplicate"] == 2

    total = await session.scalar(select(func.count()).select_from(CollectBaseItem))
    assert total == 2
