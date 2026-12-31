"""C6 请求级诊断：URL 脱敏与每 run 64 条事件上限。"""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.execution.diagnostics import TRACE_LIMIT, TraceRecorder, url_diag
from app.modules.system import queue
from app.modules.system.models import JobEvent

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


def test_url_diag_keeps_only_host_and_path_hash() -> None:
    diag = url_diag("https://api.bilibili.com/x/v2/reply/main?oid=123&secret-ish=abc")

    assert set(diag) == {"host", "path_sha256"}
    assert diag["host"] == "api.bilibili.com"
    assert len(diag["path_sha256"]) == 16 and "oid" not in str(diag)
    other = url_diag("https://api.bilibili.com/x/v2/reply/reply?secret-ish=abc")
    assert other["path_sha256"] != diag["path_sha256"]


async def test_trace_recorder_caps_events_per_run(session: AsyncSession) -> None:
    run = await queue.enqueue(session, type_="collect", payload={})
    recorder = TraceRecorder(session, run.id)

    for index in range(TRACE_LIMIT + 10):
        await recorder.record("request_started", f"e{index}", {"host": "h", "path_sha256": "x"})

    total = await session.scalar(
        select(func.count(JobEvent.id)).where(JobEvent.run_id == run.id)
    )
    assert total == TRACE_LIMIT
    assert recorder.used == TRACE_LIMIT
