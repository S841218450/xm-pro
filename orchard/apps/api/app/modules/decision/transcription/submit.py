"""转写提交（submit）：幂等入队 + 占位 pending；永不向采集回调抛异常。

service 只认 `TranscriptionJob` / 稳定指纹 / job_run 队列；平台差异由 adapter 提供。
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.utils import utc_now
from app.modules.system import queue
from app.modules.system.models import (
    JOB_PENDING,
    JOB_RUNNING,
    JOB_SUCCEEDED,
    JobRun,
)

from ..constants import TRANSCRIBE_TYPE
from ..models import CollectBaseItem
from .contract import (
    MODE_DISABLED,
    SubmitReceipt,
    TranscriptionJob,
    normalize_transcription_request,
    resolve_adapter,
)
from .states import TRANSCRIPT_PENDING, TRANSCRIPT_SUCCESS

DEDUPE_KEY_MAX = 160


def _dedupe_key(platform: str, video_id: str, fingerprint: str) -> str:
    raw = f"transcribe:{platform}:{video_id}:{fingerprint}"
    if len(raw) <= DEDUPE_KEY_MAX:
        return raw
    return f"transcribe:{platform}:{hashlib.sha256(raw.encode()).hexdigest()}"


def _mark_pending(item: CollectBaseItem) -> None:
    if item.transcript_state != TRANSCRIPT_SUCCESS:
        item.transcript_state = TRANSCRIPT_PENDING


async def submit_transcription(
    session: AsyncSession,
    *,
    item: CollectBaseItem,
    platform: str | None = None,
    request: Mapping[str, Any] | None = None,
    mode: str | None = None,
    video_id: str | None = None,
    task_id: str = "",
    run_id: str = "",
    max_attempts: int = 3,
) -> SubmitReceipt:
    """幂等 submit：同配置重复提交复用；failed 的旧 job 重排；入队后占位 pending。"""
    try:
        cleaned = normalize_transcription_request(request)
        effective_mode = str(mode or cleaned.get("mode") or MODE_DISABLED).strip().lower()
        if effective_mode == MODE_DISABLED:
            return SubmitReceipt(status="disabled")
        cleaned["mode"] = effective_mode
        if not platform:
            return SubmitReceipt(status="error", error="platform is required")

        from .adapters import ensure_builtin_adapters  # noqa: PLC0415 - 避免包导入环

        ensure_builtin_adapters()
        adapter = resolve_adapter(platform)
        resolved_id = str(video_id or adapter.video_id_from_source(item.source_url or "")).strip()
        if not resolved_id:
            return SubmitReceipt(status="error", error="cannot resolve video_id from source_url")
        job = TranscriptionJob(
            platform=adapter.platforms[0],
            video_id=resolved_id,
            source_url=item.source_url or "",
            snapshot={
                "title": item.title,
                "published_at": item.published_at.isoformat() if item.published_at else None,
            },
            request=cleaned,
            task_id=task_id,
            run_id=run_id,
            max_attempts=max_attempts,
        )
        fingerprint = adapter.build_fingerprint(job)
        dedupe = _dedupe_key(job.platform, job.video_id, fingerprint)

        existing = await session.scalar(select(JobRun).where(JobRun.dedupe_key == dedupe))
        if existing is not None:
            if existing.status in (JOB_PENDING, JOB_RUNNING):
                return SubmitReceipt(
                    status="reused", job_id=existing.id, action="reuse_active_job"
                )
            if existing.status == JOB_SUCCEEDED:
                return SubmitReceipt(
                    status="reused", job_id=existing.id, action="reuse_success_job"
                )
            existing.status = JOB_PENDING
            existing.run_after = utc_now()
            existing.finished_at = None
            existing.error = None
            existing.attempts = 0
            existing.worker_id = None
            existing.lease_expires_at = None
            _mark_pending(item)
            await session.flush()
            return SubmitReceipt(status="queued", job_id=existing.id, action="retry_existing")

        payload = {
            "platform": job.platform,
            "video_id": job.video_id,
            "source_url": job.source_url,
            "snapshot": dict(job.snapshot),
            "request": dict(job.request),
            "task_id": job.task_id,
            "run_id": job.run_id,
            "credential_ref": job.credential_ref,
            "max_attempts": job.max_attempts,
            "base_item_id": item.id,
        }
        job_run = await queue.enqueue(
            session,
            type_=TRANSCRIBE_TYPE,
            payload=payload,
            scope_key=f"transcribe:{job.platform}:{job.video_id}",
            dedupe_key=dedupe,
        )
        _mark_pending(item)
        await session.flush()
        return SubmitReceipt(status="queued", job_id=job_run.id, action="new_job")
    except Exception as exc:  # noqa: BLE001 - submit 永不向采集回调抛异常
        return SubmitReceipt(
            status="error",
            error=f"{type(exc).__name__}: {exc}"[:300],
            retryable=True,
        )
