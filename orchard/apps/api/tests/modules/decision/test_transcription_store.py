"""转写持久化 store：片级缓存命中、用量记录，并与 engine 接线。"""

import wave
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectTranscriptChunk, CollectTranscriptUsage
from app.modules.decision.transcription.engine import AsrConfig, run_asr
from app.modules.decision.transcription.store import DbChunkStore

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


async def test_put_get_and_usage(session: AsyncSession) -> None:
    store = DbChunkStore(session, platform="bilibili", source_item_id="item1")
    assert await store.get_text("sha1") is None
    await store.put(
        audio_sha256="sha1", text="片段", duration_ms=1000, chunk_seconds=100, chunk_index=0
    )
    await store.put(
        audio_sha256="sha1", text="片段更新", duration_ms=1200, chunk_seconds=100, chunk_index=0
    )
    await store.add_usage(1000, "deepseek", "deepseek-asr")

    assert await store.get_text("sha1") == "片段更新"
    assert await session.scalar(select(func.count(CollectTranscriptChunk.id))) == 1
    assert await session.scalar(select(func.count(CollectTranscriptUsage.id))) == 1
    usage = await session.scalar(select(CollectTranscriptUsage))
    assert usage is not None and usage.duration_ms == 1000 and usage.provider == "deepseek"


def _wav(path: Path) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * (16000 * 30))


async def _noop(_seconds: float) -> None:
    return None


async def test_engine_hits_persistent_cache_on_second_run(
    session: AsyncSession, tmp_path: Path
) -> None:
    source = tmp_path / "a.wav"
    _wav(source)
    calls = 0

    async def transcribe(key, audio, *, filename, timeout_seconds):
        nonlocal calls
        calls += 1
        return "持久化命中", 1000

    store = DbChunkStore(session, platform="bilibili", source_item_id="item1")
    config = AsrConfig(api_key="k", chunk_seconds=30)
    first = await run_asr(
        source, config=config, work_dir=tmp_path / "o1", transcribe_fn=transcribe,
        sleep=_noop, chunk_store=store,
    )
    assert first.status == "success" and calls == 1

    second = await run_asr(
        source, config=config, work_dir=tmp_path / "o2", transcribe_fn=transcribe,
        sleep=_noop, chunk_store=DbChunkStore(session, platform="bilibili", source_item_id="item1"),
    )
    assert second.status == "success" and second.text == "持久化命中" and calls == 1
    assert await session.scalar(select(func.count(CollectTranscriptUsage.id))) == 1
