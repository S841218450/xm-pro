"""管理入口手动提交转写：service.transcribe_info 识别平台并入队。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectBaseItem
from app.modules.decision.service.infos import transcribe_info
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


async def test_manual_transcribe_infers_bilibili(session: AsyncSession) -> None:
    item = CollectBaseItem(
        subtask_id="s1", fingerprint="fp1", title="视频",
        source_url="https://www.bilibili.com/video/BV1abcdefghi/",
        first_seen_at=NOW, last_seen_at=NOW,
    )
    session.add(item)
    await session.flush()
    payload = SimpleNamespace(
        mode="subtitle_then_asr", platform=None, request={"cookie": "secret"}
    )

    out = await transcribe_info(session, item.id, payload)

    assert out.status == "queued" and out.job_id
    job = await session.scalar(select(JobRun).where(JobRun.id == out.job_id))
    assert job is not None and job.type == "transcribe"
    assert "cookie" not in job.payload["request"]
    count = await session.scalar(select(func.count(JobRun.id)))
    assert count == 1
