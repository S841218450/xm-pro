"""asr_runner 接线：request→AsrConfig；PreparedAudio/Path → engine → TranscriptionResult。"""

import wave
from pathlib import Path

import pytest

from app.modules.decision.transcription import asr_runner as mod
from app.modules.decision.transcription.contract import TranscriptionJob
from app.modules.decision.transcription.engine import AsrConfig

pytestmark = pytest.mark.asyncio


def test_config_from_request_defaults_and_overrides() -> None:
    cfg = mod.config_from_request(
        {"chunk_seconds": 60, "max_retries": 1, "local_model": "small"},
        api_key="k",
    )
    assert cfg.chunk_seconds == 60 and cfg.retry_count == 1 and cfg.local_model == "small"
    assert cfg.api_key == "k" and cfg.use_deepseek is True
    no_key = mod.config_from_request({}, api_key="")
    assert no_key.use_deepseek is False and no_key.chunk_seconds == 100


def _wav(path: Path, seconds: int = 30) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * (16000 * seconds))


async def test_runner_runs_engine_with_local_fallback(tmp_path: Path, monkeypatch) -> None:
    async def fake_local_runner(path: Path) -> str:
        return "本地转写"

    monkeypatch.setattr(mod, "make_local_runner", lambda **kwargs: fake_local_runner)
    source = tmp_path / "a.wav"
    _wav(source)
    config = AsrConfig(api_key="", use_deepseek=False, chunk_seconds=30, local_model="tiny")
    runner = mod.make_asr_runner(
        config, work_dir=tmp_path / "out",
        sleep=lambda _s: __import__("asyncio").sleep(0),
    )
    job = TranscriptionJob(platform="example", video_id="v1", request={"mode": "subtitle_then_asr"})

    result = await runner(job, source)

    assert result.status == "success" and result.text == "本地转写"
