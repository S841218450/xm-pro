"""ASR 片级循环：逐片识别、空文本重试、退避、本地回退、缓存/用量。"""

import wave
from pathlib import Path

import pytest

from app.modules.decision.transcription.deepseek import DeepSeekAsrError
from app.modules.decision.transcription.engine import AsrConfig, run_asr

pytestmark = pytest.mark.asyncio


def _wav(path: Path, seconds: int = 65) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        for index in range(seconds):
            block = bytearray(b"\x00\x00" * 16000)
            block[0] = index % 256
            w.writeframes(bytes(block))


async def _noop(_seconds: float) -> None:
    return None


async def test_chunks_and_usage(tmp_path: Path) -> None:
    source = tmp_path / "a.wav"
    _wav(source)
    calls: list[int] = []
    cache: dict[str, str] = {}
    usage: list[tuple[int, str]] = []

    async def transcribe(key, audio, *, filename, timeout_seconds):
        calls.append(len(audio))
        return f"片段{len(calls)}", 2000

    result = await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30), work_dir=tmp_path / "out",
        transcribe_fn=transcribe, cache=cache, usage=usage, sleep=_noop,
    )

    assert result.status == "success" and result.source == "asr"
    assert len(calls) == 3 and "片段1" in result.text and "片段3" in result.text
    assert len(cache) == 3 and len(usage) == 3

    await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30), work_dir=tmp_path / "out2",
        transcribe_fn=transcribe, cache=cache, usage=usage, sleep=_noop,
    )
    assert len(calls) == 3  # 第二次全部命中缓存，不再调用


async def test_empty_text_retry_and_backoff(tmp_path: Path) -> None:
    source = tmp_path / "a.wav"
    _wav(source, 30)
    calls = 0

    async def transcribe(key, audio, *, filename, timeout_seconds):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise DeepSeekAsrError("empty", failure_kind="empty_text")
        if calls == 2:
            raise DeepSeekAsrError("busy", failure_kind="provider_temporary_error", retryable=True)
        return "ok", 1000

    result = await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30, retry_count=2),
        work_dir=tmp_path / "out", transcribe_fn=transcribe, sleep=_noop,
    )
    assert calls == 3 and result.status == "success" and result.text == "ok"


async def test_local_fallback_on_deepseek_failure(tmp_path: Path) -> None:
    source = tmp_path / "a.wav"
    _wav(source, 30)

    async def transcribe(key, audio, *, filename, timeout_seconds):
        raise DeepSeekAsrError("quota", failure_kind="quota_insufficient")

    async def local(path: Path) -> str:
        return "本地转写"

    result = await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30), work_dir=tmp_path / "out",
        transcribe_fn=transcribe, local_runner=local, sleep=_noop,
    )
    assert result.status == "success" and result.text == "本地转写"
    assert result.model == "tiny"


async def test_no_local_runner_returns_failed(tmp_path: Path) -> None:
    source = tmp_path / "a.wav"
    _wav(source, 30)

    async def transcribe(key, audio, *, filename, timeout_seconds):
        raise DeepSeekAsrError("denied", failure_kind="credential_invalid")

    result = await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30), work_dir=tmp_path / "out",
        transcribe_fn=transcribe, sleep=_noop,
    )
    assert result.status == "failed" and "chunk 0" in result.error


async def test_adaptive_circuit_switches_remaining_chunks_to_local(tmp_path: Path) -> None:
    from app.modules.decision.transcription.adaptive import AdaptiveCircuit

    source = tmp_path / "a.wav"
    _wav(source, 120)
    calls = 0

    async def transcribe(key, audio, *, filename, timeout_seconds):
        nonlocal calls
        calls += 1
        raise DeepSeekAsrError(
            "busy", failure_kind="provider_temporary_error", retryable=True
        )

    async def local(path: Path) -> str:
        return "local"

    now = [0.0]
    circuit = AdaptiveCircuit(clock=lambda: now[0])
    result = await run_asr(
        source, config=AsrConfig(api_key="k", chunk_seconds=30, retry_count=0),
        work_dir=tmp_path / "out", transcribe_fn=transcribe, local_runner=local,
        sleep=_noop, adaptive=circuit,
    )
    assert result.status == "success" and result.text == "local local local local"
    assert calls == 3 and circuit.degraded is True  # 第 4 片不再调用 DeepSeek
