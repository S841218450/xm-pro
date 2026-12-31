"""转写 runner：begin→running；success 终态；失败退避与终态。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectBaseItem
from app.modules.decision.transcription.contract import TranscriptionResult
from app.modules.decision.transcription.runner import (
    begin_transcription,
    complete_transcription,
)
from app.modules.decision.transcription.submit import submit_transcription
from app.modules.system import queue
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


async def _claimed(session: AsyncSession) -> tuple[CollectBaseItem, JobRun]:
    item = CollectBaseItem(
        subtask_id="s1", fingerprint="fp1", title="测试视频",
        source_url="https://www.bilibili.com/video/BV1abcdefghi/",
        first_seen_at=NOW, last_seen_at=NOW,
    )
    session.add(item)
    await session.flush()
    receipt = await submit_transcription(
        session, platform="bilibili", item=item,
        request={"mode": "subtitle_then_asr"}, video_id="BV1abcdefghi"
    )
    run = await queue.claim(session, worker_id="w1", type_="transcribe")
    assert run is not None and run.id == receipt.job_id
    return item, run


async def test_begin_then_success_writes_item_and_job(session: AsyncSession) -> None:
    item, run = await _claimed(session)
    got = await begin_transcription(session, run)
    assert got is not None and got.transcript_state == "running"

    status = await complete_transcription(
        session, got, run,
        TranscriptionResult(text="转写全文", status="success", source="asr", model="deepseek-asr"),
        now=NOW,
    )

    assert status == JOB_SUCCEEDED
    assert item.transcript_state == "success" and item.transcript_text == "转写全文"
    assert item.transcript_source == "asr" and item.transcript_model == "deepseek-asr"
    assert item.transcript_at == NOW
    job = await session.get(JobRun, run.id)
    assert job is not None and job.status == JOB_SUCCEEDED and job.stats is not None
    assert job.stats["transcript_source"] == "asr"


async def test_failure_backoff_until_terminal_failed(session: AsyncSession) -> None:
    item, run = await _claimed(session)
    await begin_transcription(session, run)
    bad = TranscriptionResult(status="failed", error="provider down")

    first = await complete_transcription(session, item, run, bad, now=NOW)
    job = await session.get(JobRun, run.id)
    assert first == JOB_PENDING and job is not None and job.status == JOB_PENDING
    assert item.transcript_state == "pending" and job.attempts == 1

    for expected_attempt in (2, 3):
        later = job.run_after + timedelta(seconds=1)
        claimed = await queue.claim(
            session, worker_id="w1", type_="transcribe", now=later
        )
        assert claimed is not None and claimed.attempts == expected_attempt
        await begin_transcription(session, claimed)
        status = await complete_transcription(session, item, claimed, bad, now=later)
        job = await session.get(JobRun, claimed.id)
        assert job is not None
        if expected_attempt == 2:
            assert status == JOB_PENDING
        else:
            assert status == JOB_FAILED and job.status == JOB_FAILED
            assert item.transcript_state == "failed"
