"""本地 faster-whisper ASR 兜底：模型实例按名称进程级缓存，整片识别。"""

from __future__ import annotations

import asyncio
import html
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

_MODEL_CACHE: dict[str, Any] = {}
_TAG_RE = re.compile(r"<[^>]*>")


def _clean_text(value: Any) -> str:
    return " ".join(_TAG_RE.sub(" ", html.unescape(str(value or ""))).split())


def reset_model_cache() -> None:
    """清空模型缓存（测试/切换模型配置后）。"""
    _MODEL_CACHE.clear()


def _transcribe_sync(audio_path: Path, *, model: str = "tiny") -> str:
    """同步识别：faster-whisper 未安装抛 RunTimeError（由上层转 failed）。"""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("faster-whisper dependency is not installed") from exc
    key = str(model or "tiny").strip() or "tiny"
    instance = _MODEL_CACHE.get(key)
    if instance is None:
        instance = WhisperModel(key)
        _MODEL_CACHE[key] = instance
    segments, _info = instance.transcribe(str(audio_path))
    return " ".join(_clean_text(getattr(seg, "text", "")) for seg in segments).strip()


async def local_transcribe(
    audio_path: Path, *, model: str = "tiny", timeout_seconds: float = 300.0
) -> str:
    """异步包装：在线程里跑整片识别，超时抛 TimeoutError。"""
    return await asyncio.wait_for(
        asyncio.to_thread(_transcribe_sync, audio_path, model=model),
        timeout=float(timeout_seconds),
    )


def make_local_runner(
    *, model: str = "tiny", timeout_seconds: float = 300.0
) -> Callable[[Path], Awaitable[str]]:
    """生成 engine 需要的 `async (Path) -> str` 本地 runner。"""

    async def runner(path: Path) -> str:
        return await local_transcribe(path, model=model, timeout_seconds=timeout_seconds)

    return runner
