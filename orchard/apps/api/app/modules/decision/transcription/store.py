"""转写片级缓存 / 用量持久化（collect_transcript_chunk / collect_transcript_usage）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectTranscriptChunk, CollectTranscriptUsage


class DbChunkStore:
    """engine 用的 async store：读/写片缓存、记用量（绑定当前 job 上下文）。"""

    def __init__(
        self,
        session: AsyncSession,
        *,
        platform: str = "",
        source_item_id: str = "",
        engine: str = "deepseek",
    ) -> None:
        self._session = session
        self._platform = platform
        self._source_item_id = source_item_id
        self._engine = engine

    async def get_text(self, audio_sha256: str) -> str | None:
        stmt = select(CollectTranscriptChunk.text).where(
            CollectTranscriptChunk.audio_sha256 == audio_sha256,
            CollectTranscriptChunk.engine == self._engine,
        )
        value = await self._session.scalar(stmt)
        return str(value) if value else None

    async def put(
        self,
        *,
        audio_sha256: str,
        text: str,
        duration_ms: int,
        chunk_seconds: int,
        chunk_index: int,
    ) -> None:
        existing = await self._session.scalar(
            select(CollectTranscriptChunk).where(
                CollectTranscriptChunk.audio_sha256 == audio_sha256,
                CollectTranscriptChunk.engine == self._engine,
            )
        )
        if existing is None:
            self._session.add(
                CollectTranscriptChunk(
                    audio_sha256=audio_sha256,
                    engine=self._engine,
                    text=text,
                    duration_ms=int(duration_ms or 0),
                    chunk_seconds=int(chunk_seconds),
                    chunk_index=int(chunk_index),
                    platform=self._platform,
                    source_item_id=self._source_item_id,
                )
            )
        else:
            existing.text = text
            existing.duration_ms = int(duration_ms or 0)
        await self._session.flush()

    async def add_usage(self, duration_ms: int, provider: str, model: str) -> None:
        self._session.add(
            CollectTranscriptUsage(
                duration_ms=max(0, int(duration_ms or 0)),
                provider=str(provider or "deepseek"),
                model=str(model or ""),
            )
        )
        await self._session.flush()
