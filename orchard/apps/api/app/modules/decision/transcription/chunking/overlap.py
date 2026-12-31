"""重叠切片 + 静音吸附（S3A）。

口径来源：docs/plans/社媒视频转写全链路异步化改造方案_2026-12-23.md 2.3 / 2.4；
M0 验证实现：crawler_platform/tmp/asr_async_spike/v2_overlap_spike.py。

设计要点（与 M0 结论一致）：

- 名义边界 ``k * chunk_seconds`` 各自独立做静音吸附（±``snap_search_seconds`` 内
  取最近静音段中心），不按上一片边界递推，避免累计漂移；
- 第 0 片 ``[0, e1]``，第 k 片 ``[e_k - overlap, e_{k+1}]``，最后一片终点=总时长；
- 每片实际时长 = chunk_seconds + overlap + 吸附位移，必须守住 API 的 ≤120 秒与
  ≤8 MiB（16 kHz / 单声道 / 16-bit PCM）护栏；越界时回退到名义边界，再不行收紧起点；
- 只写调用方给的 ``work_dir``（通常是 Worker 本地临时目录），不创建持久共享存储。

本模块只用标准库（``wave`` / ``array``），不依赖 numpy / ffmpeg。
"""
from __future__ import annotations

import hashlib
import math
import sys
import wave
from array import array
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from operator import mul
from pathlib import Path

from .wav import AudioChunk

SAMPLE_RATE = 16000  # 采样率：DeepSeek ASR 要求 16 kHz
SAMPLE_WIDTH = 2  # 采样位宽：16-bit = 2 字节
CHANNELS = 1  # 声道数：单声道
WAV_HEADER_BYTES = 44  # 标准 PCM WAV 头长度，切字节偏移时用

DEFAULT_CHUNK_SECONDS = 100.0  # 100 秒切片
MIN_CHUNK_SECONDS = 30.0  # 切片下限，过短会放大请求数
MAX_CHUNK_SECONDS = 115.0  # 切片上限，给 120 秒 API 限制留余量
DEFAULT_OVERLAP_SECONDS = 2.0  # 相邻切片重叠，避免切词
MAX_OVERLAP_SECONDS = 3.0  # 切片重叠上限

# DeepSeek ASR 单请求上限：≤120 秒、≤8 MiB（16 kHz 单声道 16-bit = 32 KB/s）。
MAX_API_AUDIO_SECONDS = 120.0  # 单请求音频时长上限（秒）
MAX_CHUNK_BYTES = 8 * 1024 * 1024  # 单请求文件大小上限（8 MiB）

DEFAULT_SNAP_SEARCH_SECONDS = 1.0  # 切点向前找静音的最大搜索范围
DEFAULT_SILENCE_FRAME_MS = 20  # 静音检测帧长（毫秒）
MIN_SILENCE_FRAME_MS = 20  # 静音帧长下限
MAX_SILENCE_FRAME_MS = 30  # 静音帧长上限
DEFAULT_SILENCE_MIN_GAP_SECONDS = 0.2  # 判定为静音段的最短间隔
DEFAULT_SILENCE_THRESHOLD_RATIO = 0.10  # 静音阈值＝响度分位数 × 该比例
DEFAULT_SILENCE_PERCENTILE = 90.0  # 计算响度基准所用分位数
DEFAULT_SILENCE_FLOOR_RMS = 1e-5  # RMS 下限，避免全静音音频阈值为 0

_EPSILON = 1e-6  # 浮点比较容差


@dataclass(frozen=True)
class ChunkWindow:
    """一片的全局时间窗（秒）与边界来源说明。"""

    index: int
    start_seconds: float
    end_seconds: float
    end_snap: str = "fixed"
    nominal_end_seconds: float | None = None
    overlap_with_previous_seconds: float = 0.0

    @property
    def duration_seconds(self) -> float:
        return self.end_seconds - self.start_seconds


@dataclass(frozen=True)
class OverlapChunk(AudioChunk):
    """写出的重叠分片；兼容 ``AudioChunk`` 的 index/start/end/path/sha256。"""

    end_snap: str = "fixed"
    nominal_end_seconds: float | None = None


def _check_wav_format(wav_file: wave.Wave_read) -> None:
    """与 chunking._check_chunk_format 同口径（文案保持一致，便于上层透传）。"""
    if int(wav_file.getnchannels()) != CHANNELS:
        raise ValueError("audio must be mono for DeepSeek chunking")
    if int(wav_file.getsampwidth()) != SAMPLE_WIDTH:
        raise ValueError("audio must be 16-bit PCM for DeepSeek chunking")
    if int(wav_file.getframerate()) != SAMPLE_RATE:
        raise ValueError("audio must be 16 kHz for DeepSeek chunking")


def validate_overlap_params(
    *,
    chunk_seconds: float,
    overlap_seconds: float,
    snap_search_seconds: float = DEFAULT_SNAP_SEARCH_SECONDS,
    silence_frame_ms: int = DEFAULT_SILENCE_FRAME_MS,
    silence_min_gap_seconds: float = DEFAULT_SILENCE_MIN_GAP_SECONDS,
    silence_threshold_ratio: float = DEFAULT_SILENCE_THRESHOLD_RATIO,
    silence_percentile: float = DEFAULT_SILENCE_PERCENTILE,
) -> None:
    """参数护栏：越界直接报错，不做静默纠正（配置层已负责回落默认值）。"""
    if not (MIN_CHUNK_SECONDS <= float(chunk_seconds) <= MAX_CHUNK_SECONDS):
        raise ValueError(
            f"chunk_seconds must be within {MIN_CHUNK_SECONDS:g}-"
            f"{MAX_CHUNK_SECONDS:g}, got {chunk_seconds!r}"
        )
    if not (0.0 <= float(overlap_seconds) <= MAX_OVERLAP_SECONDS):
        raise ValueError(
            f"overlap_seconds must be within 0-{MAX_OVERLAP_SECONDS:g}, got {overlap_seconds!r}"
        )
    if float(overlap_seconds) >= float(chunk_seconds) / 2.0:
        raise ValueError("overlap_seconds must be less than chunk_seconds / 2")
    if not (0.0 <= float(snap_search_seconds) <= float(chunk_seconds) / 2.0):
        raise ValueError("snap_search_seconds must be within 0 and chunk_seconds / 2")
    if not (MIN_SILENCE_FRAME_MS <= int(silence_frame_ms) <= MAX_SILENCE_FRAME_MS):
        raise ValueError(
            f"silence_frame_ms must be within {MIN_SILENCE_FRAME_MS}-{MAX_SILENCE_FRAME_MS}, "
            f"got {silence_frame_ms!r}"
        )
    if float(silence_min_gap_seconds) < 0.0:
        raise ValueError("silence_min_gap_seconds must not be negative")
    if not (0.0 < float(silence_threshold_ratio) <= 1.0):
        raise ValueError("silence_threshold_ratio must be within (0, 1]")
    if not (0.0 < float(silence_percentile) <= 100.0):
        raise ValueError("silence_percentile must be within (0, 100]")


def _percentile(values: Sequence[float], percentile: float) -> float:
    """线性插值分位数（与 numpy.percentile 默认口径一致）。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile / 100.0
    low = int(math.floor(rank))
    high = min(low + 1, len(ordered) - 1)
    fraction = rank - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def _frame_rms(samples: Sequence[int], frame_samples: int) -> list[float]:
    """逐帧 RMS（归一化到 0–1，与 M0 的 int16/32768 口径一致）。"""
    if frame_samples <= 0:
        return []
    frame_count = len(samples) // frame_samples
    rms: list[float] = []
    for index in range(frame_count):
        frame = samples[index * frame_samples : (index + 1) * frame_samples]
        energy = sum(map(mul, frame, frame))
        rms.append(math.sqrt(energy / float(frame_samples)) / 32768.0)
    return rms


def _samples_from_pcm(raw: bytes) -> array[int]:
    samples = array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":  # WAV 的 PCM 是小端
        samples.byteswap()
    return samples


def _rms_from_wav(wav_file: wave.Wave_read, frame_samples: int) -> list[float]:
    """流式读取 WAV 帧并计算逐帧 RMS，避免把整条音频读进内存。"""
    rms: list[float] = []
    carry: array[int] = array("h")
    block_frames = frame_samples * 256
    while True:
        raw = wav_file.readframes(block_frames)
        if not raw:
            break
        block = _samples_from_pcm(raw)
        if carry:
            block = carry + block
        usable = (len(block) // frame_samples) * frame_samples
        if usable:
            rms.extend(_frame_rms(block[:usable], frame_samples))
            carry = block[usable:]
        else:
            carry = block
    return rms


def _silence_gaps_from_rms(
    rms: Sequence[float],
    *,
    frame_seconds: float,
    min_gap_seconds: float,
    threshold_ratio: float,
    percentile: float,
    floor_rms: float,
) -> list[tuple[float, float]]:
    if not rms:
        return []
    threshold = max(_percentile(rms, percentile) * threshold_ratio, floor_rms)
    gaps: list[tuple[float, float]] = []
    start_frame: int | None = None
    for index, value in enumerate(rms):
        quiet = value < threshold
        if quiet and start_frame is None:
            start_frame = index
        elif not quiet and start_frame is not None:
            end_frame = index
            if (end_frame - start_frame) * frame_seconds + _EPSILON >= min_gap_seconds:
                gaps.append((start_frame * frame_seconds, end_frame * frame_seconds))
            start_frame = None
    if start_frame is not None:
        end_frame = len(rms)
        if (end_frame - start_frame) * frame_seconds + _EPSILON >= min_gap_seconds:
            gaps.append((start_frame * frame_seconds, end_frame * frame_seconds))
    return gaps


def detect_silence_gaps(
    samples: Sequence[int],
    *,
    sample_rate: int = SAMPLE_RATE,
    frame_ms: int = DEFAULT_SILENCE_FRAME_MS,
    min_gap_seconds: float = DEFAULT_SILENCE_MIN_GAP_SECONDS,
    threshold_ratio: float = DEFAULT_SILENCE_THRESHOLD_RATIO,
    percentile: float = DEFAULT_SILENCE_PERCENTILE,
    floor_rms: float = DEFAULT_SILENCE_FLOOR_RMS,
) -> list[tuple[float, float]]:
    """在 int16 采样序列上找静音段（秒）；阈值 = max(p90 RMS * ratio, floor)。

    ``frame_ms`` 约定 20–30 ms；静音段长度 ≥ ``min_gap_seconds`` 才计入。
    """
    if not (MIN_SILENCE_FRAME_MS <= int(frame_ms) <= MAX_SILENCE_FRAME_MS):
        raise ValueError(
            f"frame_ms must be within {MIN_SILENCE_FRAME_MS}-"
            f"{MAX_SILENCE_FRAME_MS}, got {frame_ms!r}"
        )
    frame_samples = int(sample_rate * int(frame_ms) / 1000)
    if frame_samples <= 0:
        return []
    rms = _frame_rms(samples, frame_samples)
    return _silence_gaps_from_rms(
        rms,
        frame_seconds=frame_samples / float(sample_rate),
        min_gap_seconds=float(min_gap_seconds),
        threshold_ratio=float(threshold_ratio),
        percentile=float(percentile),
        floor_rms=float(floor_rms),
    )


def detect_wav_silences(
    audio_path: Path,
    *,
    frame_ms: int = DEFAULT_SILENCE_FRAME_MS,
    min_gap_seconds: float = DEFAULT_SILENCE_MIN_GAP_SECONDS,
    threshold_ratio: float = DEFAULT_SILENCE_THRESHOLD_RATIO,
    percentile: float = DEFAULT_SILENCE_PERCENTILE,
    floor_rms: float = DEFAULT_SILENCE_FLOOR_RMS,
) -> list[tuple[float, float]]:
    """读取 16 kHz 单声道 16-bit WAV，返回静音段 [(start_seconds, end_seconds), ...]。"""
    if not (MIN_SILENCE_FRAME_MS <= int(frame_ms) <= MAX_SILENCE_FRAME_MS):
        raise ValueError(
            f"frame_ms must be within {MIN_SILENCE_FRAME_MS}-"
            f"{MAX_SILENCE_FRAME_MS}, got {frame_ms!r}"
        )
    with wave.open(str(audio_path), "rb") as source:
        _check_wav_format(source)
        frame_samples = int(int(source.getframerate()) * int(frame_ms) / 1000)
        if frame_samples <= 0:
            return []
        rms = _rms_from_wav(source, frame_samples)
    return _silence_gaps_from_rms(
        rms,
        frame_seconds=frame_samples / float(SAMPLE_RATE),
        min_gap_seconds=float(min_gap_seconds),
        threshold_ratio=float(threshold_ratio),
        percentile=float(percentile),
        floor_rms=float(floor_rms),
    )


def snap_boundary_to_silence(
    target_seconds: float,
    silences: Iterable[tuple[float, float]],
    total_seconds: float,
    *,
    search_seconds: float = DEFAULT_SNAP_SEARCH_SECONDS,
) -> tuple[float, str]:
    """把名义边界吸附到 ±search 内最近的静音段中心；找不到就原样返回。

    返回值第二项是边界来源（``end`` / ``snapped(a-b)`` / ``no_silence_in_window``）。
    """
    target = float(target_seconds)
    total = float(total_seconds)
    if target >= total:
        return total, "end"
    if search_seconds <= 0:
        return target, "no_silence_in_window"
    candidates: list[tuple[float, float, float, float]] = []
    for gap_start, gap_end in silences:
        start = float(gap_start)
        end = float(gap_end)
        if end <= start:
            continue
        center = (start + end) / 2.0
        if abs(center - target) <= float(search_seconds) + _EPSILON:
            candidates.append((abs(center - target), center, start, end))
    if not candidates:
        return target, "no_silence_in_window"
    _, center, gap_start, gap_end = min(candidates)
    snapped = max(0.0, min(total, center))
    return snapped, f"snapped({gap_start:.2f}-{gap_end:.2f})"


def _window_limits_exceeded(start_seconds: float, end_seconds: float) -> bool:
    if end_seconds - start_seconds > MAX_API_AUDIO_SECONDS + _EPSILON:
        return True
    frames = int(round(end_seconds * SAMPLE_RATE)) - int(round(start_seconds * SAMPLE_RATE))
    return frames * SAMPLE_WIDTH + WAV_HEADER_BYTES > MAX_CHUNK_BYTES


def plan_chunk_windows(
    total_seconds: float,
    *,
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS,
    overlap_seconds: float = DEFAULT_OVERLAP_SECONDS,
    silences: Iterable[tuple[float, float]] = (),
    snap: bool = True,
    snap_search_seconds: float = DEFAULT_SNAP_SEARCH_SECONDS,
) -> list[ChunkWindow]:
    """规划重叠分片时间窗（纯函数）。

    名义边界 ``k * chunk_seconds`` 独立吸附静音；第 0 片 ``[0, e1]``，
    第 k 片 ``[e_k - overlap_seconds, e_{k+1}]``，末片终点=总时长。
    """
    validate_overlap_params(
        chunk_seconds=chunk_seconds,
        overlap_seconds=overlap_seconds,
        snap_search_seconds=snap_search_seconds,
    )
    total = float(total_seconds)
    if total <= 0:
        return []
    gap_list = [(float(start), float(end)) for start, end in silences if float(end) > float(start)]
    chunk = float(chunk_seconds)
    overlap = float(overlap_seconds)

    boundaries: list[tuple[float, float, str]] = []  # (end, nominal_end, end_snap)
    index = 1
    while index * chunk < total - _EPSILON:
        target = index * chunk
        if snap:
            end, how = snap_boundary_to_silence(
                target, gap_list, total, search_seconds=snap_search_seconds
            )
        else:
            end, how = target, "fixed"
        end = min(max(end, 0.0), total)
        if end >= total - _EPSILON:
            boundaries.append((total, total, "end"))
            break
        if boundaries and end <= boundaries[-1][0] + _EPSILON:
            end, how = target, "guard_nominal"
        boundaries.append((end, target, how))
        index += 1
    if not boundaries or boundaries[-1][0] < total - _EPSILON:
        boundaries.append((total, total, "end"))

    windows: list[ChunkWindow] = []
    previous_end = 0.0
    for position, (end, nominal, how) in enumerate(boundaries):
        start = 0.0 if position == 0 else max(0.0, previous_end - overlap)
        label = how
        if _window_limits_exceeded(start, end):
            # 回退 1：放弃该终点的静音吸附，用名义边界。
            end = min(end, nominal)
            if label.startswith("snapped") or label == "no_silence_in_window":
                label = "guard_nominal"
            if _window_limits_exceeded(start, end):
                # 回退 2：收紧起点（重叠会小于配置值，但绝不突破 120s / 8 MiB）。
                start = max(0.0, end - MAX_API_AUDIO_SECONDS)
                label = f"{label}+guard_clamped"
            if end - start > MAX_API_AUDIO_SECONDS + _EPSILON:
                raise ValueError("chunk window still exceeds the API audio limit after guard")
        if end <= start + _EPSILON:
            # 理论上不会发生（参数校验已保证 chunk_seconds 远大于吸附位移），保守跳过。
            continue
        windows.append(
            ChunkWindow(
                index=len(windows),
                start_seconds=start,
                end_seconds=end,
                end_snap=label,
                nominal_end_seconds=nominal,
                overlap_with_previous_seconds=(
                    0.0 if not windows else max(0.0, previous_end - start)
                ),
            )
        )
        previous_end = end
    return windows


def split_wav_overlap(
    audio_path: Path,
    *,
    work_dir: Path,
    chunk_seconds: float = DEFAULT_CHUNK_SECONDS,
    overlap_seconds: float = DEFAULT_OVERLAP_SECONDS,
    snap: bool = True,
    snap_search_seconds: float = DEFAULT_SNAP_SEARCH_SECONDS,
    silence_frame_ms: int = DEFAULT_SILENCE_FRAME_MS,
    silence_min_gap_seconds: float = DEFAULT_SILENCE_MIN_GAP_SECONDS,
    silence_threshold_ratio: float = DEFAULT_SILENCE_THRESHOLD_RATIO,
    silence_percentile: float = DEFAULT_SILENCE_PERCENTILE,
) -> list[OverlapChunk]:
    """静音吸附 + 重叠切片写 WAV 到 work_dir；返回带 index/start/end/path/sha256 的片。"""
    validate_overlap_params(
        chunk_seconds=chunk_seconds,
        overlap_seconds=overlap_seconds,
        snap_search_seconds=snap_search_seconds,
        silence_frame_ms=silence_frame_ms,
        silence_min_gap_seconds=silence_min_gap_seconds,
        silence_threshold_ratio=silence_threshold_ratio,
        silence_percentile=silence_percentile,
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    with wave.open(str(audio_path), "rb") as source:
        _check_wav_format(source)
        frame_rate = int(source.getframerate())
        total_frames = int(source.getnframes())
        if total_frames <= 0:
            raise ValueError("audio is empty")
        total_seconds = total_frames / float(frame_rate)

    silences: list[tuple[float, float]] = []
    if snap:
        silences = detect_wav_silences(
            audio_path,
            frame_ms=silence_frame_ms,
            min_gap_seconds=silence_min_gap_seconds,
            threshold_ratio=silence_threshold_ratio,
            percentile=silence_percentile,
        )
    windows = plan_chunk_windows(
        total_seconds,
        chunk_seconds=chunk_seconds,
        overlap_seconds=overlap_seconds,
        silences=silences,
        snap=snap,
        snap_search_seconds=snap_search_seconds,
    )
    overlap_frames = int(round(float(overlap_seconds) * frame_rate))
    chunks: list[OverlapChunk] = []
    previous_end_frame = 0
    with wave.open(str(audio_path), "rb") as source:
        for window in windows:
            end_frame = min(total_frames, max(0, int(round(window.end_seconds * frame_rate))))
            start_frame = max(0, int(round(window.start_seconds * frame_rate)))
            if window.index > 0:
                # 保证实际重叠帧数与配置一致（配置为整秒时逐帧相等）。
                start_frame = max(start_frame, previous_end_frame - overlap_frames)
            start_frame = min(start_frame, end_frame)
            frames = end_frame - start_frame
            if frames <= 0:
                continue
            source.setpos(start_frame)
            pcm = source.readframes(frames)
            if len(pcm) != frames * SAMPLE_WIDTH:
                raise ValueError("audio ended before the planned chunk window")
            destination = work_dir / f"chunk-{window.index:04d}.wav"
            with wave.open(str(destination), "wb") as target:
                target.setnchannels(CHANNELS)
                target.setsampwidth(SAMPLE_WIDTH)
                target.setframerate(frame_rate)
                target.writeframes(pcm)
            file_bytes = destination.read_bytes()
            if len(file_bytes) > MAX_CHUNK_BYTES:
                raise ValueError("chunk wav exceeds the 8 MiB API limit")
            chunks.append(
                OverlapChunk(
                    index=window.index,
                    start_seconds=start_frame / float(frame_rate),
                    end_seconds=end_frame / float(frame_rate),
                    path=destination,
                    sha256=hashlib.sha256(file_bytes).hexdigest(),
                    end_snap=window.end_snap,
                    nominal_end_seconds=window.nominal_end_seconds,
                )
            )
            previous_end_frame = end_frame
    if not chunks:
        raise ValueError("audio produced no chunks")
    return chunks
