"""转写流程骨架（voc sync pipeline 裁剪）：固定顺序、平台无关。

validate_job → fetch_subtitles → 字幕成功即返 → subtitle_only 结束 →
prepare_audio → asr_runner。所有异常收口为 failed 结果，不向上抛。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .contract import (
    MODE_DISABLED,
    MODE_SUBTITLE_ONLY,
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
    VideoTranscriptionAdapter,
)

AsrRunner = Callable[[TranscriptionJob, Any], Awaitable[TranscriptionResult]]


def _failed(error: str) -> TranscriptionResult:
    return TranscriptionResult(status="failed", error=error[:300])


def _is_success(result: TranscriptionResult | None) -> bool:
    return result is not None and result.status == "success" and bool(result.text.strip())


async def _subtitle_attempt(
    adapter: VideoTranscriptionAdapter, job: TranscriptionJob
) -> SubtitleAttempt:
    try:
        attempt = await adapter.fetch_subtitles(job)
        if isinstance(attempt, SubtitleAttempt):
            return attempt
        return SubtitleAttempt(error="subtitle adapter returned invalid attempt")
    except Exception as exc:  # noqa: BLE001 - 字幕失败交降级 ASR
        return SubtitleAttempt(error=f"{type(exc).__name__}: {exc}"[:200])


async def transcribe(
    job: TranscriptionJob,
    adapter: VideoTranscriptionAdapter,
    *,
    work_dir: Path | None = None,
    asr_runner: AsrRunner | None = None,
) -> TranscriptionResult:
    """公共唯一流程；adapter 只提供差异（字幕/音频/引擎输入）。"""
    mode = str(job.request.get("mode") or MODE_DISABLED).strip().lower()
    if mode == MODE_DISABLED:
        return _failed("transcription disabled")
    invalid = adapter.validate_job(job)
    if invalid is not None:
        return invalid

    attempt = await _subtitle_attempt(adapter, job)
    if _is_success(attempt.result):
        return attempt.result  # type: ignore[return-value]
    if attempt.terminal is not None:
        return attempt.terminal
    if mode == MODE_SUBTITLE_ONLY:
        return _failed(attempt.error or "no subtitle")
    if asr_runner is None:
        return _failed(attempt.error or "no subtitle; asr runner unavailable")

    try:
        audio = await adapter.prepare_audio(job, work_dir or Path("."))
        if audio is None:
            return _failed(attempt.error or "audio prepare unavailable")
        result = await asr_runner(job, audio)
    except Exception as exc:  # noqa: BLE001 - 引擎失败也收口成结果
        return _failed(f"{type(exc).__name__}: {exc}")
    return result if isinstance(result, TranscriptionResult) else _failed("invalid asr result")
