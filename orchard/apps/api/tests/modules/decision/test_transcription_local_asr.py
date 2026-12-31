"""本地 faster-whisper runner：文本归一、模型缓存、缺依赖、超时。"""

import asyncio
import sys
import types
from pathlib import Path

import pytest

from app.modules.decision.transcription import local_asr

pytestmark = pytest.mark.asyncio


class _FakeModel:
    instances: list["_FakeModel"] = []

    def __init__(self, name: str) -> None:
        self.name = name
        self.calls = 0
        _FakeModel.instances.append(self)

    def transcribe(self, path: str):
        self.calls += 1
        return [
            types.SimpleNamespace(text=" 你 好 "),
            types.SimpleNamespace(text="<b>世界</b>"),
        ], None


def _install_fake_whisper(monkeypatch) -> None:
    _FakeModel.instances = []
    module = types.SimpleNamespace(WhisperModel=_FakeModel)
    monkeypatch.setitem(sys.modules, "faster_whisper", module)


def test_local_transcribe_caches_model_by_name(tmp_path: Path, monkeypatch) -> None:
    _install_fake_whisper(monkeypatch)
    local_asr.reset_model_cache()
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"x")

    first = asyncio.run(local_asr.local_transcribe(wav, model="tiny"))
    again = asyncio.run(local_asr.local_transcribe(wav, model="tiny"))

    assert first == "你 好 世界" and again == first
    assert len(_FakeModel.instances) == 1 and _FakeModel.instances[0].calls == 2


def test_missing_dependency_raises_runtime_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    local_asr.reset_model_cache()
    with pytest.raises(RuntimeError, match="not installed"):
        local_asr._transcribe_sync(tmp_path / "x.wav")


async def test_local_runner_factory_and_timeout(tmp_path: Path, monkeypatch) -> None:
    _install_fake_whisper(monkeypatch)
    local_asr.reset_model_cache()
    runner = local_asr.make_local_runner(model="tiny")
    assert await runner(tmp_path / "x.wav") == "你 好 世界"

    class _SlowModel:
        def __init__(self, name: str) -> None:
            pass

        def transcribe(self, path: str):
            import time

            time.sleep(0.05)
            return [], None

    monkeypatch.setitem(
        sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=_SlowModel)
    )
    local_asr.reset_model_cache()
    with pytest.raises(TimeoutError):
        await local_asr.local_transcribe(tmp_path / "x.wav", timeout_seconds=0.001)
