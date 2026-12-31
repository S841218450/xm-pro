"""把 engine.run_asr 接成 pipeline.transcribe 所需的 asr_runner。"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .contract import TranscriptionJob, TranscriptionResult
from .engine import AsrConfig, run_asr
from .local_asr import make_local_runner


def _number(value: Any, default: float) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def config_from_request(
    request: dict[str, Any], *, api_key: str | None = None
) -> AsrConfig:
    """job.request 白名单 → AsrConfig；api key 参数优先，其次环境变量。"""
    key = api_key if api_key is not None else os.getenv("ORCHARD_DEEPSEEK_API_KEY", "")
    return AsrConfig(
        api_key=str(key or "").strip(),
        use_deepseek=bool(str(key or "").strip()),
        chunk_seconds=int(_number(request.get("chunk_seconds"), 100)),
        chunk_timeout_seconds=_number(request.get("chunk_timeout_seconds"), 120.0),
        timeout_seconds=_number(request.get("timeout_seconds"), 600.0),
        retry_count=int(_number(request.get("max_retries"), 2)),
        retry_backoff_seconds=_number(request.get("retry_backoff_seconds"), 1.0),
        retry_backoff_max_seconds=_number(request.get("retry_backoff_max_seconds"), 60.0),
        local_model=str(request.get("local_model") or "tiny"),
        local_timeout_seconds=_number(request.get("local_timeout_seconds"), 300.0),
    )


def make_asr_runner(
    config: AsrConfig,
    *,
    work_dir: Path,
    cache: dict[str, str] | None = None,
    usage: list[tuple[int, str]] | None = None,
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    adaptive: Any | None = None,
    chunk_store: Any | None = None,
) -> Callable[[TranscriptionJob, Any], Awaitable[TranscriptionResult]]:
    """pipeline 的 asr_runner：PreparedAudio/Path → engine.run_asr 全流程。"""
    local = make_local_runner(
        model=config.local_model, timeout_seconds=config.local_timeout_seconds
    )

    async def runner(job: TranscriptionJob, audio: Any) -> TranscriptionResult:
        path = Path(getattr(audio, "path", audio))
        return await run_asr(
            path,
            config=config,
            work_dir=work_dir,
            local_runner=local,
            cache=cache,
            usage=usage,
            sleep=sleep,
            adaptive=adaptive,
            chunk_store=chunk_store,
        )

    return runner
