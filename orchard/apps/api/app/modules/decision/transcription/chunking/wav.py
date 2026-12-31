"""把 16 kHz 单声道 16 位 PCM WAV 切成 DeepSeek ASR 可接受的多个 ≤120 秒片段。

采集链路在调 ASR 前已把音频转成 16 kHz 单声道 WAV（ffmpeg 默认 pcm_s16le）；
这里只做无重采样的帧切片，标准库 wave 即可完成，不依赖 ffmpeg。
"""
from __future__ import annotations

import hashlib
import logging
import math
import wave
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

_CHUNK_SAMPLE_RATE = 16000
_CHUNK_SAMPLE_WIDTH = 2
_CHUNK_CHANNELS = 1


@dataclass(frozen=True)
class AudioChunk:
    index: int
    start_seconds: float
    end_seconds: float
    path: Path
    sha256: str


def _check_chunk_format(wav_file: wave.Wave_read) -> None:
    if int(wav_file.getnchannels()) != _CHUNK_CHANNELS:
        raise ValueError("audio must be mono for DeepSeek chunking")
    if int(wav_file.getsampwidth()) != _CHUNK_SAMPLE_WIDTH:
        raise ValueError("audio must be 16-bit PCM for DeepSeek chunking")
    if int(wav_file.getframerate()) != _CHUNK_SAMPLE_RATE:
        raise ValueError("audio must be 16 kHz for DeepSeek chunking")


def wav_duration_seconds(audio_path: Path) -> float:
    """用标准库读取 WAV 帧数折算时长；非 WAV 或损坏文件直接抛错。"""
    with wave.open(str(audio_path), "rb") as wav_file:
        _check_chunk_format(wav_file)
        frame_rate = int(wav_file.getframerate())
        frames = int(wav_file.getnframes())
    if frames <= 0:
        raise ValueError("audio is empty")
    return frames / float(frame_rate)


def split_wav(audio_path: Path, *, chunk_seconds: int, work_dir: Path) -> list[AudioChunk]:
    """按 chunk_seconds 切片；片内容用 PCM 帧字节 + 标准 WAV 头写出。

    每片文件字节的 sha256 作为内容寻址缓存键：分片参数或音频变化都会得到新哈希。
    """
    if chunk_seconds <= 0:
        raise ValueError("chunk_seconds must be positive")
    work_dir.mkdir(parents=True, exist_ok=True)
    chunks: list[AudioChunk] = []
    with wave.open(str(audio_path), "rb") as source:
        _check_chunk_format(source)
        frame_rate = int(source.getframerate())
        total_frames = int(source.getnframes())
        if total_frames <= 0:
            raise ValueError("audio is empty")
        frames_per_chunk = int(chunk_seconds) * frame_rate
        chunk_count = max(1, int(math.ceil(total_frames / float(frames_per_chunk))))
        for index in range(chunk_count):
            frame_start = index * frames_per_chunk
            frames = min(frames_per_chunk, total_frames - frame_start)
            if frames <= 0:
                break
            pcm = source.readframes(frames)
            destination = work_dir / f"chunk-{index:04d}.wav"
            with wave.open(str(destination), "wb") as target:
                target.setnchannels(_CHUNK_CHANNELS)
                target.setsampwidth(_CHUNK_SAMPLE_WIDTH)
                target.setframerate(frame_rate)
                target.writeframes(pcm)
            chunks.append(
                AudioChunk(
                    index=index,
                    start_seconds=frame_start / float(frame_rate),
                    end_seconds=(frame_start + frames) / float(frame_rate),
                    path=destination,
                    sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
                )
            )
    if not chunks:
        raise ValueError("audio produced no chunks")
    return chunks
