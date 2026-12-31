"""ASR 片级调用循环（voc sync engine 裁剪）：DeepSeek 分片 + 空文本重试 + 本地回退。

片级缓存/用量先接受内存映射；DB 存储与 adaptive 熔断后续接入。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adaptive import AdaptiveCircuit
from .chunking import split_wav
from .contract import TranscriptionResult
from .deepseek import DeepSeekAsrError, transcribe_audio

EMPTY_TEXT_EXTRA_RETRIES = 1
DEEPSEEK_MODEL = "deepseek-asr"

TranscribeFn = Callable[..., Awaitable[tuple[str, int]]]
LocalRunner = Callable[[Path], Awaitable[str]]
SleepFn = Callable[[float], Awaitable[Any]]


@dataclass
class AsrConfig:
    """片级调用参数（来自 job.request 的白名单字段）。"""

    api_key: str = ""
    use_deepseek: bool = True
    chunk_seconds: int = 100
    chunk_timeout_seconds: float = 120.0
    timeout_seconds: float = 600.0
    retry_count: int = 2
    retry_backoff_seconds: float = 1.0
    retry_backoff_max_seconds: float = 60.0
    local_model: str = "tiny"
    local_timeout_seconds: float = 300.0


async def _recognize_deepseek_chunk(
    chunk: Any,
    *,
    config: AsrConfig,
    deadline: float,
    transcribe_fn: TranscribeFn,
    sleep: SleepFn,
) -> tuple[str, int]:
    """单片识别：空文本额外 1 次；可重试错误指数退避；deadline 硬闸。"""
    attempts = 0
    empty_retries = 0
    audio_bytes = chunk.path.read_bytes()
    while True:
        attempts += 1
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise DeepSeekAsrError("time budget exhausted", failure_kind="provider_temporary_error")
        try:
            text, duration_ms = await transcribe_fn(
                config.api_key,
                audio_bytes,
                filename=chunk.path.name,
                timeout_seconds=min(float(config.chunk_timeout_seconds), remaining),
            )
        except DeepSeekAsrError as exc:
            if exc.failure_kind == "empty_text" and empty_retries < EMPTY_TEXT_EXTRA_RETRIES:
                empty_retries += 1
                continue
            if not (exc.retryable and attempts <= config.retry_count):
                raise
            delay = min(
                config.retry_backoff_seconds * (2 ** (attempts - 1)),
                config.retry_backoff_max_seconds,
            )
            if delay > 0:
                if time.monotonic() + delay >= deadline:
                    raise DeepSeekAsrError(
                        "time budget exhausted while backing off",
                        failure_kind=exc.failure_kind,
                        http_status=exc.http_status,
                    ) from exc
                await sleep(delay)
            continue
        return text, duration_ms


async def run_asr(
    audio_path: Path,
    *,
    config: AsrConfig,
    work_dir: Path,
    transcribe_fn: TranscribeFn | None = None,
    local_runner: LocalRunner | None = None,
    cache: dict[str, str] | None = None,
    usage: list[tuple[int, str]] | None = None,
    sleep: SleepFn = asyncio.sleep,
    adaptive: AdaptiveCircuit | None = None,
    chunk_store: Any | None = None,
) -> TranscriptionResult:
    """逐片识别；DeepSeek 不可用/调用失败时逐片回退本地；全部失败返回 failed。"""
    caller = transcribe_fn or transcribe_audio
    chunks = split_wav(audio_path, chunk_seconds=config.chunk_seconds, work_dir=work_dir)
    budget = max(
        config.timeout_seconds,
        len(chunks) * config.chunk_timeout_seconds * (config.retry_count + 1) + 60.0,
    )
    deadline = time.monotonic() + budget
    segments: list[dict[str, float | str]] = []
    texts: list[str] = []
    model = DEEPSEEK_MODEL
    for chunk in chunks:
        cached = cache.get(chunk.sha256) if cache is not None else None
        if cached is None and chunk_store is not None:
            cached = await chunk_store.get_text(chunk.sha256)
        if cached is not None and str(cached).strip():
            text = str(cached)
        else:
            use_deepseek = config.use_deepseek and (
                adaptive is None or adaptive.allow_deepseek()
            )
            if not use_deepseek:
                if local_runner is None:
                    return TranscriptionResult(
                        status="failed",
                        error=f"ASR degraded at chunk {chunk.index}; no local runner",
                    )
                text = await local_runner(chunk.path)
                model = config.local_model or "tiny"
            else:
                try:
                    text, duration_ms = await _recognize_deepseek_chunk(
                        chunk, config=config, deadline=deadline,
                        transcribe_fn=caller, sleep=sleep,
                    )
                except DeepSeekAsrError as exc:
                    if adaptive is not None:
                        adaptive.record_failure(transient=exc.retryable)
                    if local_runner is None:
                        return TranscriptionResult(
                            status="failed", error=f"ASR failed at chunk {chunk.index}: {exc}"
                        )
                    text = await local_runner(chunk.path)
                    model = config.local_model or "tiny"
                else:
                    if adaptive is not None:
                        adaptive.record_success()
                    if cache is not None:
                        cache[chunk.sha256] = text
                    if usage is not None:
                        usage.append((duration_ms, DEEPSEEK_MODEL))
                    if chunk_store is not None:
                        await chunk_store.put(
                            audio_sha256=chunk.sha256, text=text, duration_ms=duration_ms,
                            chunk_seconds=config.chunk_seconds, chunk_index=chunk.index,
                        )
                        await chunk_store.add_usage(duration_ms, "deepseek", DEEPSEEK_MODEL)
        segments.append(
            {"start": chunk.start_seconds, "end": chunk.end_seconds, "text": text}
        )
        texts.append(text)
    return TranscriptionResult(
        text=" ".join(part.strip() for part in texts if part.strip()),
        segments=segments,
        source="asr",
        model=model,
        status="success",
    )
