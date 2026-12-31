"""C4 页级部分成功 / C5 墙钟与页边界停用：语义、终态与重试路径。"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.decision import pipeline
from app.modules.decision.collectors import (
    CollectorSpec,
    CollectorType,
    FetchTarget,
    PaginationKind,
    RiskLevel,
    TargetKind,
)
from app.modules.decision.execution.failures import FailureKind
from app.modules.decision.execution.http_fetcher import FetchError
from app.modules.decision.models import CollectKeyword, CollectPlan, CollectSetting, CollectSubtask
from app.modules.decision.pipeline import ExecuteContext, ParsedItem
from app.modules.system import queue
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 31, 6, 0, tzinfo=UTC)


class _NoParams(BaseModel):
    pass


GUARD_SPEC = CollectorSpec(
    code="fake_guard",
    name="测试守护",
    target_kind=TargetKind.NEWS,
    collector_type=CollectorType.HTTP_SEARCH,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=_NoParams,
    available_fields=["title", "source_url"],
    required_fields=["title", "source_url"],
    parser_key="fake_guard",
)


class GuardCollector:
    spec = GUARD_SPEC

    def __init__(self) -> None:
        self.requested: list[str] = []

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        self.requested.append(page_cursor)
        return [FetchTarget(url=f"http://g/{keyword}/{page_cursor}")]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return True


class OkFetcher:
    async def fetch(self, target: FetchTarget) -> str:
        return target.url


class FailOnSecondFetcher:
    def __init__(self) -> None:
        self.calls = 0

    async def fetch(self, target: FetchTarget) -> str:
        self.calls += 1
        if self.calls == 2:
            raise FetchError("boom", status=503, failure_kind=FailureKind.PROVIDER_TEMPORARY)
        return target.url


class AllTemporaryFailFetcher:
    async def fetch(self, target: FetchTarget) -> str:
        raise FetchError("boom", status=503, failure_kind=FailureKind.PROVIDER_TEMPORARY)


class NotFoundFetcher:
    async def fetch(self, target: FetchTarget) -> str:
        raise FetchError("not found", status=404, failure_kind=FailureKind.HTTP_ERROR)


class EchoParser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return [ParsedItem(source_url=url, title=f"条目 {url}", published_at=NOW)]


async def _noop() -> None:
    return None


@pytest_asyncio.fixture
async def factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _prepare(
    factory: async_sessionmaker[AsyncSession], *, max_pages: int = 5
) -> tuple[str, str]:
    async with factory() as session:
        plan = CollectPlan(name="计划", mode="backfill")
        session.add(plan)
        await session.flush()
        subtask = CollectSubtask(
            plan_id=plan.id,
            collector_code=GUARD_SPEC.code,
            collector_type=GUARD_SPEC.collector_type.value,
            risk_level=GUARD_SPEC.risk_level.value,
            keywords=["补贴"],
            params={},
            fields=GUARD_SPEC.available_fields,
            max_pages_per_keyword=max_pages,
        )
        session.add(subtask)
        await session.flush()
        await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
        run = await queue.claim(session, worker_id="w1")
        assert run is not None
        await session.commit()
        return run.id, subtask.id


async def _run(
    factory: async_sessionmaker[AsyncSession],
    *,
    fetcher: Any,
    max_pages: int = 5,
    now: Any = None,
    sleep: Any = None,
) -> tuple[dict[str, Any] | None, str, Exception | None]:
    run_id, subtask_id = await _prepare(factory, max_pages=max_pages)
    error: Exception | None = None
    stats: dict[str, Any] | None = None
    async with factory() as session:
        run = await session.get(JobRun, run_id)
        subtask = await session.get(CollectSubtask, subtask_id)
        assert run is not None and subtask is not None
        ctx = ExecuteContext(
            fetcher=fetcher,
            parser=EchoParser(),
            sleep=sleep or (lambda _s: _noop()),
            now=now or (lambda: NOW),
        )
        try:
            stats = await pipeline.execute_run(session, run, GuardCollector(), ctx)
        except Exception as exc:  # noqa: BLE001 - 模拟 jobs 的失败收口
            error = exc
            await queue.fail(session, run_id, str(exc), retry_cap=3)
            await session.commit()
        else:
            await session.commit()
    return stats, run_id, error


async def _run_state(
    factory: async_sessionmaker[AsyncSession], run_id: str
) -> tuple[str | None, dict[str, Any] | None, list[str]]:
    async with factory() as session:
        run = await session.get(JobRun, run_id)
        keywords = (
            await session.scalars(
                select(CollectKeyword).where(CollectKeyword.run_id == run_id)
            )
        ).all()
        return (
            run.status if run else None,
            run.stats if run else None,
            [row.status for row in keywords],
        )


async def test_partial_page_failure_marks_partial_failed(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    stats, run_id, error = await _run(
        factory, fetcher=FailOnSecondFetcher(), max_pages=3
    )

    assert error is None and stats is not None
    assert stats["terminated_by"] == "max_pages"
    assert stats["new"] == 2
    assert len(stats["failed_pages"]) == 1
    assert stats["failed_pages"][0]["failure_kind"] == "provider_temporary"
    status, stored, _keyword_statuses = await _run_state(factory, run_id)
    assert status == "partial_failed"
    assert stored is not None and stored["failed_pages"][0]["page"] == 2


async def test_all_pages_failed_raises_for_queue_retry(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    stats, run_id, error = await _run(factory, fetcher=AllTemporaryFailFetcher(), max_pages=2)

    assert stats is None
    assert isinstance(error, pipeline.PageFetchFailed)
    assert error.failure_kind is FailureKind.PROVIDER_TEMPORARY
    # 未写终态、关键词不标完成：队列 fail 后同一 run 重试仍会从原游标继续
    status, stored, keyword_statuses = await _run_state(factory, run_id)
    assert status == "pending"  # 走队列退避重试，不是终态 failed
    assert keyword_statuses == ["running"]
    assert stored is not None and len(stored["failed_pages"]) == 2


async def test_http_error_stops_after_one_failed_page(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    stats, _run_id, error = await _run(factory, fetcher=NotFoundFetcher(), max_pages=3)

    assert stats is None and isinstance(error, pipeline.PageFetchFailed)
    assert error.failure_kind is FailureKind.HTTP_ERROR


async def test_deadline_truncates_at_page_boundary(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    clock = {"now": NOW}

    def now() -> datetime:
        current = clock["now"]
        clock["now"] = current + timedelta(minutes=10)
        return current

    stats, run_id, error = await _run(factory, fetcher=OkFetcher(), max_pages=10, now=now)

    assert error is None and stats is not None
    assert stats["terminated_by"] == "deadline"
    assert stats["fetched"] == 1
    status, _stored, keyword_statuses = await _run_state(factory, run_id)
    assert status == "succeeded"
    assert keyword_statuses == ["canceled"]


async def test_disable_mid_run_cancels_at_next_page_boundary(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id, subtask_id = await _prepare(factory, max_pages=10)
    disabled: dict[str, bool] = {"done": False}

    async def disable_after_first_page(_seconds: float) -> None:
        if disabled["done"]:
            return
        disabled["done"] = True
        async with factory() as session:
            session.add(CollectSetting(enabled=False, disabled_collectors=[]))
            await session.commit()

    async with factory() as session:
        row = await session.get(JobRun, run_id)
        assert row is not None
        ctx = ExecuteContext(
            fetcher=OkFetcher(),
            parser=EchoParser(),
            sleep=disable_after_first_page,
            now=lambda: NOW,
        )
        stats = await pipeline.execute_run(session, row, GuardCollector(), ctx)
        await session.commit()

    assert stats["terminated_by"] == "disabled"
    assert stats["fetched"] == 1
    status, _stored, keyword_statuses = await _run_state(factory, run_id)
    assert status == "canceled"
    assert keyword_statuses == ["canceled"]
