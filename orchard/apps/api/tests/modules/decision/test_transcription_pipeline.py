"""转写公共流程：字幕优先；subtitle_only 不跑 ASR；ASR 兜底。"""

from pathlib import Path

import pytest

from app.modules.decision.transcription.contract import (
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
)
from app.modules.decision.transcription.pipeline import transcribe

pytestmark = pytest.mark.asyncio


def _job(mode: str) -> TranscriptionJob:
    return TranscriptionJob(
        platform="example", video_id="v1", request={"mode": mode}
    )


def _subtitle(text: str = "字幕全文") -> TranscriptionResult:
    return TranscriptionResult(text=text, status="success", source="subtitle")


class _Adapter:
    def __init__(self, attempt: SubtitleAttempt) -> None:
        self.attempt = attempt
        self.prepared = 0

    def validate_job(self, job: TranscriptionJob) -> TranscriptionResult | None:
        return None

    async def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt:
        return self.attempt

    async def prepare_audio(self, job: TranscriptionJob, work_dir: Path):
        self.prepared += 1
        return "audio.wav"


async def test_subtitle_success_returns_without_asr() -> None:
    adapter = _Adapter(SubtitleAttempt(result=_subtitle()))
    called = False

    async def asr(job, audio):
        nonlocal called
        called = True
        return TranscriptionResult(text="asr", status="success")

    result = await transcribe(_job("subtitle_then_asr"), adapter, asr_runner=asr)  # type: ignore[arg-type]
    assert result.source == "subtitle" and not called and adapter.prepared == 0


async def test_subtitle_only_does_not_call_asr() -> None:
    adapter = _Adapter(SubtitleAttempt(error="no subtitle"))
    result = await transcribe(_job("subtitle_only"), adapter, asr_runner=None)  # type: ignore[arg-type]
    assert result.status == "failed" and "no subtitle" in result.error


async def test_no_subtitle_falls_back_to_asr() -> None:
    adapter = _Adapter(SubtitleAttempt(error="no subtitle"))

    async def asr(job, audio):
        return TranscriptionResult(text="asr", status="success", source="asr", model="deepseek-asr")

    result = await transcribe(_job("subtitle_then_asr"), adapter, asr_runner=asr)  # type: ignore[arg-type]
    assert result.status == "success" and result.source == "asr"
    assert adapter.prepared == 1


async def test_adapter_exception_is_captured_as_failed() -> None:
    class _Boom(_Adapter):
        async def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt:
            raise RuntimeError("boom")

    adapter = _Boom(SubtitleAttempt())
    result = await transcribe(_job("subtitle_only"), adapter)  # type: ignore[arg-type]
    assert result.status == "failed" and "boom" in result.error
