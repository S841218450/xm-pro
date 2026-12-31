"""转写 worker 入口：begin→pipeline→complete 全链路（fake adapter/asr_runner）。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectBaseItem
from app.modules.decision.transcription.contract import (
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
)
from app.modules.decision.transcription.worker import execute_transcription_job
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


class _Adapter:
    def __init__(self, attempt: SubtitleAttempt) -> None:
        self.attempt = attempt

    def validate_job(self, job: TranscriptionJob) -> TranscriptionResult | None:
        return None

    async def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt:
        return self.attempt

    async def prepare_audio(self, job: TranscriptionJob, work_dir):
        return "audio"


async def _claimed(
    session: AsyncSession, *, item_id: str = ""
) -> tuple[CollectBaseItem | None, JobRun]:
    item = CollectBaseItem(
        subtask_id="s1", fingerprint="fp1", title="t", source_url="https://b/",
        first_seen_at=NOW, last_seen_at=NOW,
    )
    session.add(item)
    await session.flush()
    await queue.enqueue(
        session, type_="transcribe",
        payload={"platform": "example", "video_id": "v1",
                 "request": {"mode": "subtitle_then_asr"},
                 "base_item_id": item_id or item.id},
    )
    claimed = await queue.claim(session, worker_id="w1", type_="transcribe")
    assert claimed is not None
    return item, claimed


async def test_subtitle_success_through_worker(session: AsyncSession) -> None:
    item, run = await _claimed(session)
    adapter = _Adapter(SubtitleAttempt(result=TranscriptionResult(
        text="字幕全文", status="success", source="subtitle"
    )))

    status = await execute_transcription_job(session, run, adapter=adapter)  # type: ignore[arg-type]

    assert status == "succeeded" and item.transcript_state == "success"
    assert item.transcript_text == "字幕全文" and item.transcript_source == "subtitle"
    job = await session.get(JobRun, run.id)
    assert job is not None and job.status == "succeeded"


async def test_no_subtitle_uses_injected_asr_runner(session: AsyncSession) -> None:
    item, run = await _claimed(session)
    adapter = _Adapter(SubtitleAttempt(error="no subtitle"))

    async def asr_runner(job, audio):
        return TranscriptionResult(
            text="语音转写", status="success", source="asr", model="deepseek-asr"
        )

    status = await execute_transcription_job(
        session, run, adapter=adapter, asr_runner=asr_runner  # type: ignore[arg-type]
    )

    assert status == "succeeded" and item.transcript_text == "语音转写"
    assert item.transcript_source == "asr" and item.transcript_model == "deepseek-asr"


async def test_failed_result_schedules_retry(session: AsyncSession) -> None:
    item, run = await _claimed(session)
    adapter = _Adapter(SubtitleAttempt(error="no subtitle"))

    async def asr_runner(job, audio):
        return TranscriptionResult(status="failed", error="provider down")

    status = await execute_transcription_job(
        session, run, adapter=adapter, asr_runner=asr_runner  # type: ignore[arg-type]
    )

    assert status == "pending" and item.transcript_state == "pending"
    job = await session.get(JobRun, run.id)
    assert job is not None and job.status == "pending" and job.attempts == 1


async def test_missing_base_item_fails_job(session: AsyncSession) -> None:
    _, run = await _claimed(session, item_id="missing-id")
    adapter = _Adapter(SubtitleAttempt())

    status = await execute_transcription_job(session, run, adapter=adapter)  # type: ignore[arg-type]

    assert status == "failed"
    job = await session.get(JobRun, run.id)
    assert job is not None and job.status == "failed" and job.error == "base item not found"
