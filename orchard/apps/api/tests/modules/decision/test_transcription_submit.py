"""转写 submit：幂等入队、复用、失败重排、占位 pending。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectBaseItem
from app.modules.decision.transcription.submit import submit_transcription
from app.modules.system.models import JOB_FAILED, JOB_PENDING, JOB_SUCCEEDED, JobRun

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


async def _item(session: AsyncSession) -> CollectBaseItem:
    item = CollectBaseItem(
        subtask_id="s1", fingerprint="fp1", title="测试视频",
        source_url="https://www.bilibili.com/video/BV1abcdefghi/",
        first_seen_at=NOW, last_seen_at=NOW,
    )
    session.add(item)
    await session.flush()
    return item


async def test_submit_enqueues_once_and_marks_pending(session: AsyncSession) -> None:
    item = await _item(session)
    request = {"mode": "subtitle_then_asr", "asr_model": "small", "cookie": "secret"}

    receipt = await submit_transcription(session, platform="bilibili", item=item, request=request)

    assert receipt.status == "queued" and receipt.action == "new_job" and receipt.job_id
    assert item.transcript_state == "pending"
    run = await session.scalar(select(JobRun).where(JobRun.id == receipt.job_id))
    assert run is not None and run.type == "transcribe" and run.status == JOB_PENDING
    assert run.payload["video_id"] == "BV1abcdefghi"
    assert "cookie" not in run.payload["request"]

    again = await submit_transcription(session, platform="bilibili", item=item, request=request)
    assert again.status == "reused" and again.action == "reuse_active_job"
    assert again.job_id == receipt.job_id
    count = await session.scalar(select(func.count(JobRun.id)).where(JobRun.type == "transcribe"))
    assert count == 1


async def test_submit_reuses_success_and_retries_failed(session: AsyncSession) -> None:
    item = await _item(session)
    receipt = await submit_transcription(
        session, platform="bilibili", item=item,
        request={"mode": "subtitle_then_asr"}, video_id="BV1abcdefghi"
    )
    run = await session.get(JobRun, receipt.job_id)
    assert run is not None

    run.status = JOB_SUCCEEDED
    await session.flush()
    success = await submit_transcription(
        session, platform="bilibili", item=item,
        request={"mode": "subtitle_then_asr"}, video_id="BV1abcdefghi"
    )
    assert success.status == "reused" and success.action == "reuse_success_job"

    run.status = JOB_FAILED
    run.attempts = 3
    await session.flush()
    retry = await submit_transcription(
        session, platform="bilibili", item=item,
        request={"mode": "subtitle_then_asr"}, video_id="BV1abcdefghi"
    )
    assert retry.status == "queued" and retry.action == "retry_existing"
    assert run.status == JOB_PENDING and run.attempts == 0 and item.transcript_state == "pending"


async def test_submit_disabled_does_not_enqueue(session: AsyncSession) -> None:
    item = await _item(session)
    receipt = await submit_transcription(session, item=item, mode="disabled")
    assert receipt.status == "disabled" and receipt.job_id == ""
    count = await session.scalar(select(func.count(JobRun.id)))
    assert count == 0
    assert item.transcript_state == "not_applicable"
