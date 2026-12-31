"""音频准备 helper：playurl 取 URL、WAV 时长、ffmpeg 查找、adapter playurl 流程。"""

import json
import wave
from pathlib import Path

import pytest

from app.modules.decision.transcription.adapters import bilibili as bili
from app.modules.decision.transcription.audio import (
    audio_url_from_playurl_data,
    find_ffmpeg,
    wav_duration_seconds,
)
from app.modules.decision.transcription.contract import TranscriptionJob

pytestmark = pytest.mark.asyncio

VIEW = {"code": 0, "data": {"aid": 12345, "cid": 999, "duration": 10}}
PLAYURL = {"code": 0, "data": {"dash": {"audio": [
    {"baseUrl": "https://cdn.example/audio.m4s"},
]}}}


def test_audio_url_variants() -> None:
    assert audio_url_from_playurl_data(PLAYURL["data"]) == "https://cdn.example/audio.m4s"
    assert audio_url_from_playurl_data({"dash": {"audio": [{"base_url": "https://x/a"}]}}) == "https://x/a"
    assert audio_url_from_playurl_data({"dash": {"video": []}}) == ""


def test_wav_duration_reads_frames(tmp_path: Path) -> None:
    path = tmp_path / "x.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000)
    assert wav_duration_seconds(path) == pytest.approx(1.0)


def test_find_ffmpeg_prefers_env(monkeypatch) -> None:
    monkeypatch.setenv("ORCHARD_FFMPEG", "/custom/ffmpeg")
    assert find_ffmpeg() == "/custom/ffmpeg"


class _Fetcher:
    async def fetch(self, target):  # noqa: ANN001
        if "web-interface/view" in target.url:
            return json.dumps(VIEW)
        if "playurl" in target.url:
            assert "fnval=16" in target.url
            return json.dumps(PLAYURL)
        raise AssertionError(target.url)


async def test_adapter_prepare_audio_pipeline(tmp_path: Path, monkeypatch) -> None:
    calls: list[str] = []

    async def fake_download(url, dest, headers):  # noqa: ANN001
        calls.append(url)
        dest.write_bytes(b"x" * 100)

    async def fake_convert(src, dst):  # noqa: ANN001
        dst.write_bytes(b"x" * 100)

    monkeypatch.setattr(bili, "download_binary", fake_download)
    monkeypatch.setattr(bili, "convert_to_wav", fake_convert)
    monkeypatch.setattr(bili, "wav_duration_seconds", lambda path: 9.0)
    adapter = bili.BilibiliTranscriptionAdapter(fetcher=_Fetcher())
    job = TranscriptionJob(
        platform="bilibili", video_id="BV1abcdefghi", request={"mode": "subtitle_then_asr"}
    )

    audio = await adapter.prepare_audio(job, tmp_path)

    assert audio is not None and audio.path.suffix == ".wav"
    assert len(audio.cleanup) == 2 and calls == ["https://cdn.example/audio.m4s"]
