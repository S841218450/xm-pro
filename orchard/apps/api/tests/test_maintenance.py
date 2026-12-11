"""采集数据保留测试：raw 原始行与失败快照按保留期成对清理。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.core.config import settings
from app.core.files import save_text
from app.db.base import Base
from app.modules.decision.models import CollectRawItem
from app.modules.decision.ops.maintenance import cleanup_expired_data
from app.modules.system.models import FileAsset

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 11, 6, 0, tzinfo=UTC)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


def _raw(fetched_at: datetime, fingerprint: str) -> CollectRawItem:
    return CollectRawItem(
        run_id="8008000000000000001",
        keyword_id=None,
        subtask_id="1007000000000000001",
        source_url=f"http://example.com/{fingerprint}",
        payload={"title": fingerprint},
        fingerprint=fingerprint,
        fingerprint_algo="v1",
        fetched_at=fetched_at,
        filtered_by=None,
    )


async def test_cleanup_drops_expired_raw_and_assets(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    session.add_all(
        [
            _raw(NOW - timedelta(days=120), "old"),
            _raw(NOW - timedelta(days=5), "fresh"),
        ]
    )
    path, size = await save_text("collect_failure/run-old/snap.html", "<html>old</html>")
    session.add(
        FileAsset(
            kind="collect_failure_html",
            path=path,
            content_type="text/html",
            size_bytes=size,
            ref_type="job_run",
            ref_id="8008000000000000001",
            created_at=NOW - timedelta(days=120),
        )
    )
    await session.flush()

    result = await cleanup_expired_data(session, keep_days=90, now=NOW)

    assert result.raw_deleted == 1
    assert result.assets_deleted == 1
    assert result.files_deleted == 1
    assert await session.scalar(select(func.count(CollectRawItem.id))) == 1
    assert await session.scalar(select(func.count(FileAsset.id))) == 0
    assert not (tmp_path / path).exists()


async def test_cleanup_is_noop_when_nothing_expired(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    session.add(_raw(NOW - timedelta(days=1), "fresh"))
    await session.flush()

    result = await cleanup_expired_data(session, keep_days=90, now=NOW)

    assert (result.raw_deleted, result.assets_deleted, result.files_deleted) == (0, 0, 0)
    assert await session.scalar(select(func.count(CollectRawItem.id))) == 1
