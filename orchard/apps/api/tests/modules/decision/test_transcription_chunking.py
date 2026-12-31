"""转写分片：100s/30s 窗口、2s 重叠、WAV 切片与 sha256。"""

import wave
from pathlib import Path

from app.modules.decision.transcription.chunking import (
    plan_chunk_windows,
    split_wav_overlap,
    wav_duration_seconds,
)


def _write_wav(path: Path, seconds: float) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * int(16000 * seconds))


def test_windows_with_overlap_no_snap() -> None:
    windows = plan_chunk_windows(70, chunk_seconds=30, overlap_seconds=2, snap=False)
    assert [(w.start_seconds, w.end_seconds) for w in windows] == [
        (0.0, 30.0), (28.0, 60.0), (58.0, 70.0),
    ]


def test_split_wav_overlap_writes_chunks_and_hashes(tmp_path: Path) -> None:
    source = tmp_path / "in.wav"
    _write_wav(source, 70)
    assert wav_duration_seconds(source) == 70.0

    chunks = split_wav_overlap(
        source, work_dir=tmp_path / "out", chunk_seconds=30, overlap_seconds=2, snap=False
    )

    assert len(chunks) == 3
    assert [round(c.end_seconds - c.start_seconds) for c in chunks] == [30, 32, 12]
    assert all(c.path.exists() and len(c.sha256) == 64 for c in chunks)
    assert wav_duration_seconds(chunks[1].path) == 32.0
    assert chunks[0].sha256 != chunks[1].sha256
