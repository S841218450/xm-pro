"""转写 worker 执行入口：begin → pipeline.transcribe → complete。

由队列 consumer claim 到 `type=transcribe` 后调用；平台差异由 adapter 提供。
"""

from __future__ import annotations

import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.system import queue
from app.modules.system.models import JOB_FAILED, JobRun

from .adaptive import AdaptiveCircuit
from .asr_runner import config_from_request, make_asr_runner
from .contract import (
    TranscriptionJob,
    TranscriptionResult,
    VideoTranscriptionAdapter,
    resolve_adapter,
)
from .pipeline import transcribe
from .runner import begin_transcription, complete_transcription
from .store import DbChunkStore

AsrRunner = Callable[[TranscriptionJob, Any], Awaitable[TranscriptionResult]]

# 每个 transcribe-worker 进程一份：DeepSeek 熔断状态跨 job 共享（voc S-C 口径）
_ADAPTIVE = AdaptiveCircuit()


def job_from_payload(payload: dict[str, Any]) -> TranscriptionJob:
    """job_run.payload → TranscriptionJob（缺省字段按空）。"""
    return TranscriptionJob(
        platform=str(payload.get("platform") or ""),
        video_id=str(payload.get("video_id") or ""),
        source_url=str(payload.get("source_url") or ""),
        snapshot=payload.get("snapshot") or {},
        request=payload.get("request") or {},
        task_id=str(payload.get("task_id") or ""),
        run_id=str(payload.get("run_id") or ""),
        credential_ref=str(payload.get("credential_ref") or ""),
        max_attempts=int(payload.get("max_attempts") or 3),
    )


async def execute_transcription_job(
    session: AsyncSession,
    run: JobRun,
    *,
    adapter: VideoTranscriptionAdapter | None = None,
    asr_runner: AsrRunner | None = None,
    work_dir: Path | None = None,
    api_key: str | None = None,
) -> str:
    """执行一条已 claim 的 transcribe job；返回 job_run 终态/中间态。"""
    payload = dict(run.payload or {})
    job = job_from_payload(payload)
    item = await begin_transcription(session, run)
    if item is None:
        await queue.finish(session, run.id, status=JOB_FAILED, error="base item not found")
        return JOB_FAILED

    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    if work_dir is None:
        temp_dir = tempfile.TemporaryDirectory(prefix="orchard-asr-")
        work_dir = Path(temp_dir.name)
    try:
        if adapter is None or asr_runner is None:
            from .adapters import ensure_builtin_adapters  # noqa: PLC0415

            ensure_builtin_adapters()
        if adapter is None:
            adapter = resolve_adapter(job.platform)
        try:
            if asr_runner is None:
                config = config_from_request(dict(job.request), api_key=api_key)
                asr_runner = make_asr_runner(
                    config,
                    work_dir=work_dir,
                    adaptive=_ADAPTIVE,
                    chunk_store=DbChunkStore(
                        session,
                        platform=job.platform,
                        source_item_id=str(item.id),
                    ),
                )
            result = await transcribe(
                job, adapter, work_dir=work_dir, asr_runner=asr_runner
            )
        except Exception as exc:  # noqa: BLE001 - 执行失败收口成结果
            result = TranscriptionResult(
                status="failed", error=f"{type(exc).__name__}: {str(exc)[:200]}"
            )
        return await complete_transcription(session, item, run, result)
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()


def make_transcribe_handler(
    session_factory: async_sessionmaker[AsyncSession], *, api_key: str | None = None
) -> Callable[[JobRun], Awaitable[None]]:
    """worker consumer 用 handler：执行一条 transcribe job 并提交。"""

    async def handle(run: JobRun) -> None:
        async with session_factory() as session:
            await execute_transcription_job(session, run, api_key=api_key)
            await session.commit()

    return handle
