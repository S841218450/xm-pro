"""采集后自动提交转写：run 的 raw→base 关联，只对有 transcription_platform 的采集器生效。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.collectors import get_collector
from app.modules.decision.models import (
    CollectBaseItem,
    CollectPlan,
    CollectRawItem,
    CollectSubtask,
)
from app.modules.decision.transcription.auto import submit_after_collect
from app.modules.system import queue
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 31, tzinfo=UTC)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


async def test_bilibili_search_declares_transcription_platform() -> None:
    spec = get_collector("bilibili_search")
    assert spec is not None and spec.transcription_platform == "bilibili"


async def test_submit_after_collect_creates_transcribe_job(session: AsyncSession) -> None:
    plan = CollectPlan(name="t", mode="continuous")
    session.add(plan)
    await session.flush()
    subtask = CollectSubtask(
        plan_id=plan.id, collector_code="bilibili_search", collector_type="http_search",
        risk_level="low", keywords=["k"], params={}, fields=["title"],
    )
    session.add(subtask)
    await session.flush()
    run = await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
    url = "https://www.bilibili.com/video/BV1abcdefghi/"
    session.add(CollectBaseItem(
        subtask_id=subtask.id, fingerprint="fp1", title="视频", source_url=url,
        first_seen_at=NOW, last_seen_at=NOW,
    ))
    session.add(CollectRawItem(
        run_id=run.id, subtask_id=subtask.id, source_url=url, payload={},
        fingerprint="fp1", fetched_at=NOW, filtered_by=None,
    ))
    await session.flush()

    accepted = await submit_after_collect(session, run=run, subtask=subtask)

    assert accepted == 1
    count = await session.scalar(select(func.count(JobRun.id)).where(JobRun.type == "transcribe"))
    assert count == 1
    item = await session.scalar(select(CollectBaseItem).where(CollectBaseItem.fingerprint == "fp1"))
    assert item is not None and item.transcript_state == "pending"
