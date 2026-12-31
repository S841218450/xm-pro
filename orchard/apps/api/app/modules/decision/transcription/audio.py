"""转写音频准备：playurl DASH 音轨 → 下载 → ffmpeg 16k/mono WAV。

ffmpeg 查找顺序：显式路径 > imageio-ffmpeg 捆绑 > PATH；stderr 显式带进异常。
"""

from __future__ import annotations

import asyncio
import os
import shutil
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class AudioPrepareError(RuntimeError):
    """音频准备失败（playurl 无音轨 / 下载失败 / ffmpeg 缺失或转换失败）。"""


@dataclass
class PreparedAudio:
    """转换后的 WAV 及清理文件（调用方 finally 清理）。"""

    path: Path
    cleanup: tuple[Path, ...] = ()


def audio_url_from_playurl_data(data: Mapping[str, Any]) -> str:
    """playurl(fnval=16) data：dash.audio[0].baseUrl/base_url/url。"""
    dash = data.get("dash") if isinstance(data, Mapping) else None
    if not isinstance(dash, Mapping):
        return ""
    audio = dash.get("audio")
    if not isinstance(audio, list):
        return ""
    for item in audio:
        if not isinstance(item, Mapping):
            continue
        for key in ("baseUrl", "base_url", "url"):
            value = str(item.get(key) or "").strip()
            if value:
                return value
    return ""


def find_ffmpeg() -> str:
    """显式 env > imageio-ffmpeg > PATH。"""
    override = os.environ.get("ORCHARD_FFMPEG", "").strip()
    if override:
        return override
    try:
        import imageio_ffmpeg

        exe = str(imageio_ffmpeg.get_ffmpeg_exe())
        if exe:
            return exe
    except Exception:  # noqa: BLE001 - 可选依赖缺失走 PATH
        pass
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise AudioPrepareError("找不到 ffmpeg（设置 ORCHARD_FFMPEG 或安装 imageio-ffmpeg）")


async def download_binary(url: str, dest: Path, headers: Mapping[str, str]) -> None:
    """流式下载音频到 dest（真二进制；不经过只收文本的 HttpxFetcher）。"""
    import httpx

    dest.parent.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(follow_redirects=True, timeout=120.0) as client:
        async with client.stream("GET", url, headers=dict(headers)) as resp:
            if resp.status_code >= 400:
                raise AudioPrepareError(f"音频下载失败：HTTP {resp.status_code}")
            with dest.open("wb") as handle:
                async for chunk in resp.aiter_bytes():
                    handle.write(chunk)
    if dest.stat().st_size < 44:
        raise AudioPrepareError("音频文件为空或过小")


def wav_duration_seconds(path: Path) -> float:
    """读取 WAV 帧数/采样率得到实测时长；读不了抛 AudioPrepareError。"""
    try:
        with wave.open(str(path), "rb") as reader:
            rate = reader.getframerate()
            return reader.getnframes() / rate if rate else 0.0
    except Exception as exc:  # noqa: BLE001
        raise AudioPrepareError(f"WAV 不可读：{type(exc).__name__}") from exc


async def convert_to_wav(source: Path, target: Path, *, ffmpeg: str | None = None) -> None:
    """ffmpeg → 16k 单声道 WAV；stderr 带进异常。"""
    exe = ffmpeg or find_ffmpeg()
    args = [
        exe, "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "16000", "-f", "wav",
        str(target),
    ]
    proc = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        detail = stderr.decode("utf-8", "replace").strip()[-500:]
        raise AudioPrepareError(f"ffmpeg 转换失败（exit {proc.returncode}）：{detail}")
    if not target.exists() or target.stat().st_size <= 44:
        raise AudioPrepareError("ffmpeg 输出 WAV 为空或缺少头")
