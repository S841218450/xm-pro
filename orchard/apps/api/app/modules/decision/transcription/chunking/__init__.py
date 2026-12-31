"""转写音频分片：100s 默认窗口、相邻 2s 重叠、切点静音吸附（voc 实现迁移）。"""

from .overlap import (
    ChunkWindow,
    OverlapChunk,
    detect_wav_silences,
    plan_chunk_windows,
    split_wav_overlap,
)
from .wav import AudioChunk, split_wav, wav_duration_seconds

__all__ = [
    "AudioChunk",
    "ChunkWindow",
    "OverlapChunk",
    "detect_wav_silences",
    "plan_chunk_windows",
    "split_wav",
    "split_wav_overlap",
    "wav_duration_seconds",
]
