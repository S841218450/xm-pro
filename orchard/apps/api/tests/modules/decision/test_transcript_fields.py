"""ASR 二期最小字段：collect_base_item 转写列与状态常量。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision.models import CollectBaseItem
from app.modules.decision.schemas.infos import InfoOut
from app.modules.decision.transcription import (
    TRANSCRIPT_FAILED,
    TRANSCRIPT_NOT_APPLICABLE,
    TRANSCRIPT_STATES,
    TRANSCRIPT_SUCCESS,
    TRANSCRIPT_TERMINAL,
)

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 31, tzinfo=UTC)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


def _item(**kwargs: object) -> CollectBaseItem:
    return CollectBaseItem(
        subtask_id="s1", fingerprint="fp1", title="t", source_url="http://x",
        first_seen_at=NOW, last_seen_at=NOW, **kwargs,
    )


def test_transcript_states_cover_voc_s1_5() -> None:
    assert TRANSCRIPT_STATES == (
        "not_applicable", "pending", "running", "success", "failed", "stalled",
    )
    assert TRANSCRIPT_TERMINAL == frozenset({TRANSCRIPT_SUCCESS, TRANSCRIPT_FAILED})


async def test_collect_base_item_defaults_to_not_applicable(session: AsyncSession) -> None:
    item = _item()
    session.add(item)
    await session.flush()
    assert item.transcript_state == TRANSCRIPT_NOT_APPLICABLE
    assert item.transcript_source is None and item.transcript_text is None


async def test_info_out_exposes_transcript_fields_from_attributes(
    session: AsyncSession,
) -> None:
    item = _item(
        transcript_state=TRANSCRIPT_SUCCESS, transcript_source="asr",
        transcript_model="deepseek-asr", transcript_text="全文转录", transcript_at=NOW,
    )
    session.add(item)
    await session.flush()
    out = InfoOut.model_validate(item)
    assert out.transcript_state == TRANSCRIPT_SUCCESS
    assert out.transcript_source == "asr" and out.transcript_model == "deepseek-asr"
    assert out.transcript_text == "全文转录" and out.transcript_at == NOW
