"""公共采集流程测试：分页循环、断点续跑、去重、过滤、终止条件、埋点。

全部用注入的假抓取/假解析/假时钟，不连网络、不睡真实时间。
"""

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  注册全部模型
from app.db.base import Base
from app.modules.decision import pipeline
from app.modules.decision.collectors import (
    CollectorSpec,
    CollectorType,
    FetchTarget,
    PaginationKind,
    RiskLevel,
    TargetKind,
    get_collector,
)
from app.modules.decision.models import (
    CollectBaseItem,
    CollectKeyword,
    CollectPlan,
    CollectRawItem,
    CollectSubtask,
    GoodsPriceSnapshot,
)
from app.modules.decision.pipeline import ExecuteContext, ParsedItem
from app.modules.system import queue
from app.modules.system.models import JobEvent, JobRun

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)


class _NoParams(BaseModel):
    pass


# 搜索型采集器（关键词驱动请求）；gov 是列表型，不走这条路
SEARCH_SPEC = CollectorSpec(
    code="fake_search",
    name="测试搜索型",
    target_kind=TargetKind.NEWS,
    collector_type=CollectorType.HTTP_SEARCH,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=_NoParams,
    available_fields=["title", "source_url"],
    required_fields=["title", "source_url"],
    parser_key="fake_search",
)


class FakeCollector:
    """假采集器：每页固定发一个目标 URL（page_items 只做记录用）。"""

    def __init__(self, spec: CollectorSpec) -> None:
        self.spec = spec
        self.requests: list[tuple[str, int]] = []

    async def build_targets(
        self, *, keyword: str, page_cursor: int, params: dict[str, Any]
    ) -> list[FetchTarget]:
        self.requests.append((keyword, page_cursor))
        return [FetchTarget(url=f"http://x/{keyword}/{page_cursor}")]

    def has_next(self, *, page_cursor: int, page_item_count: int, new_item_count: int) -> bool:
        return True


class FakeFetcher:
    async def fetch(self, target: FetchTarget) -> str:
        return target.url


class FakeParser:
    """URL `http://x/<keyword>/<page>` → 条目列表。"""

    def __init__(self, pages: dict[str, list[list[ParsedItem]]]) -> None:
        self.pages = pages

    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        keyword, page = url.rsplit("/", 2)[-2:]
        page_list = self.pages.get(keyword, [])
        index = int(page) - 1
        return page_list[index] if index < len(page_list) else []


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


async def _subtask(
    session: AsyncSession,
    *,
    spec: CollectorSpec | None = None,
    keywords: list[str] | None = None,
    max_pages: int = 10,
    daily_cap: int = 0,
) -> CollectSubtask:
    spec = spec or SEARCH_SPEC
    plan = CollectPlan(name=f"计划-{spec.code}", mode="backfill")
    session.add(plan)
    await session.flush()
    row = CollectSubtask(
        plan_id=plan.id,
        collector_code=spec.code,
        collector_type=spec.collector_type.value,
        risk_level=spec.risk_level.value,
        keywords=keywords or ["补贴"],
        params={},
        fields=spec.available_fields,
        max_pages_per_keyword=max_pages,
        daily_item_cap=daily_cap,
    )
    session.add(row)
    await session.flush()
    return row


async def _run(session: AsyncSession, subtask: CollectSubtask) -> JobRun:
    await queue.enqueue(session, type_="collect", payload={"subtask_id": subtask.id})
    run = await queue.claim(session, worker_id="w1")
    assert run is not None
    return run


def _item(title: str, url: str) -> ParsedItem:
    return ParsedItem(source_url=url, title=title, published_at=NOW)


async def _noop() -> None:
    return None


async def _execute(session, run, subtask, collector, pages) -> dict[str, Any]:
    ctx = ExecuteContext(
        fetcher=FakeFetcher(), parser=FakeParser(pages), sleep=lambda _s: _noop(), now=lambda: NOW
    )
    return await pipeline.execute_run(session, run, collector, ctx)


async def test_happy_path_two_keywords_and_dedupe(session: AsyncSession) -> None:
    subtask = await _subtask(session, keywords=["补贴", "农机"])
    run = await _run(session, subtask)
    pages = {
        "补贴": [
            [
                _item("关于农机购置补贴的通知", "http://g/1"),
                _item("关于补贴发放的公示公告", "http://g/2"),
            ],
            [],
        ],
        "农机": [[_item("农机报废更新补贴政策", "http://g/3")], []],
    }

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["fetched"] == 3
    assert stats["new"] == 3
    assert stats["terminated_by"] == "empty_page"
    assert await session.scalar(select(func.count(CollectRawItem.id))) == 3
    assert await session.scalar(select(func.count(CollectBaseItem.id))) == 3


async def test_base_item_carries_collector_info_type(session: AsyncSession) -> None:
    """基底行的分类来自采集器能力声明（政策走 policy，其余默认 news）。"""
    policy_spec = SEARCH_SPEC.model_copy(update={"code": "fake_policy", "info_type": "policy"})
    subtask = await _subtask(session, spec=policy_spec, keywords=["补贴"])
    run = await _run(session, subtask)
    pages = {"补贴": [[_item("关于农机购置补贴的通知", "http://g/p1")], []]}

    await _execute(session, run, subtask, FakeCollector(policy_spec), pages)

    rows = (await session.scalars(select(CollectBaseItem))).all()
    assert [row.info_type for row in rows] == ["policy"]


async def test_resume_skips_finished_keyword(session: AsyncSession) -> None:
    subtask = await _subtask(session, keywords=["补贴", "农机"])
    run = await _run(session, subtask)
    session.add(
        CollectKeyword(
            run_id=run.id, subtask_id=subtask.id, keyword="补贴", seq=0, status="succeeded"
        )
    )
    await session.flush()
    collector = FakeCollector(SEARCH_SPEC)
    pages = {"农机": [[_item("关于农机补贴新规的通知", "http://g/9")], []]}

    stats = await _execute(session, run, subtask, collector, pages)

    assert stats["fetched"] == 1
    assert {keyword for keyword, _ in collector.requests} == {"农机"}


async def test_repeat_ratio_stops_paging(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    run = await _run(session, subtask)
    same = [_item("重复的政策通知内容", "http://g/dup")]
    pages = {"补贴": [same, same, same]}

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["terminated_by"] == "repeat_ratio"
    assert stats["fetched"] == 2


async def test_within_page_duplicate_counts_once(session: AsyncSession) -> None:
    """同页两条同指纹：只入一条基底，另一条计重复（批内集合判定）。"""
    subtask = await _subtask(session)
    run = await _run(session, subtask)
    same = _item("关于同一项补贴政策的通知", "http://g/same")
    pages = {"补贴": [[same, same], []]}

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["new"] == 1
    assert stats["duplicate"] == 1
    assert await session.scalar(select(func.count(CollectBaseItem.id))) == 1


async def test_max_pages_stops_paging(session: AsyncSession) -> None:
    subtask = await _subtask(session, max_pages=2)
    run = await _run(session, subtask)
    pages = {"补贴": [[_item(f"关于第{i}项惠农补贴政策的通知", f"http://g/{i}")] for i in range(5)]}

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["terminated_by"] == "max_pages"
    assert stats["fetched"] == 2


async def test_daily_cap_stops(session: AsyncSession) -> None:
    subtask = await _subtask(session, daily_cap=1)
    run = await _run(session, subtask)
    pages = {
        "补贴": [
            [_item("第一条关于惠农补贴的通知", "http://g/1")],
            [_item("第二条关于惠农补贴的通知", "http://g/2")],
        ]
    }

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["terminated_by"] == "daily_cap"
    assert stats["fetched"] == 1


async def test_filtered_items_not_in_base(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    run = await _run(session, subtask)
    pages = {
        "补贴": [
            [
                _item("广告：超值优惠点击查看", "http://g/1"),
                _item("短", "http://g/2"),
                _item("关于耕地地力保护补贴的通知", "http://g/3"),
            ],
            [],
        ]
    }

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    assert stats["filtered"] == 2
    assert stats["persisted"] == 1
    assert await session.scalar(select(func.count(CollectBaseItem.id))) == 1
    base = (await session.scalars(select(CollectBaseItem))).first()
    # 基底行继承采集器声明的 info_type（政务采集器为 policy）
    assert base is not None and base.info_type == SEARCH_SPEC.info_type
    tags = set((await session.scalars(select(CollectRawItem.filtered_by))).all())
    assert tags == {"noise@1", "short_content@1", None}


async def test_sample_dedupe_kind_skips_base(session: AsyncSession) -> None:
    spec = get_collector("hui_nong")
    assert spec is not None
    subtask = await _subtask(session, spec=spec, keywords=["沃柑"])
    run = await _run(session, subtask)
    collector = FakeCollector(spec)
    price_item = ParsedItem(
        source_url="http://h/1",
        title="广西南宁市武鸣区 沃柑",
        published_at=NOW,
        extra={"region": "广西南宁市武鸣区", "variety": "沃柑", "price": 2.43, "unit": "元/斤"},
    )
    pages = {"*": [[price_item], []]}

    stats = await _execute(session, run, subtask, collector, pages)

    assert stats["fetched"] == 1
    assert stats["new"] == 1
    assert await session.scalar(select(func.count(CollectBaseItem.id))) == 0  # 价格不进基底
    assert await session.scalar(select(func.count(GoodsPriceSnapshot.id))) == 1


async def test_events_and_terminal_stats(session: AsyncSession) -> None:
    subtask = await _subtask(session)
    run = await _run(session, subtask)
    pages = {"补贴": [[_item("关于农机购置补贴的通知", "http://g/1")], []]}

    await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), pages)

    query = select(JobEvent.stage).where(JobEvent.run_id == run.id).order_by(JobEvent.seq)
    stages = (await session.scalars(query)).all()
    assert stages[0] == "start" and stages[-1] == "finish"
    assert "request_started" in stages and "parse_completed" in stages
    assert stages.count("fetch_page") == 2 and stages.count("response_classified") == 2
    status = await session.scalar(select(JobRun.status).where(JobRun.id == run.id))
    assert status == "succeeded"
    stats = await session.scalar(select(JobRun.stats).where(JobRun.id == run.id))
    assert stats is not None and stats["fetched"] == 1


async def test_list_collector_fetches_once_per_page_and_filters_keywords(
    session: AsyncSession,
) -> None:
    """列表型：每页只抓一次（不按关键词重复抓），关键词只做入库前过滤。"""
    spec = get_collector("gx_gov")
    assert spec is not None
    subtask = await _subtask(session, spec=spec, keywords=["补贴"])
    run = await _run(session, subtask)
    collector = FakeCollector(spec)
    pages = {
        "*": [
            [
                _item("关于耕地地力保护补贴的通知", "http://g/1"),
                _item("关于开展冬季病虫害统防统治的通知", "http://g/2"),
            ],
            [],
        ]
    }

    stats = await _execute(session, run, subtask, collector, pages)

    assert stats["fetched"] == 2
    assert stats["persisted"] == 1
    assert stats["filtered"] == 1
    assert stats["terminated_by"] == "empty_page"  # 关键词未命中不算重复，不能提前停页
    assert len(collector.requests) == 2  # 两页各一次，与关键词个数无关
    tags = set((await session.scalars(select(CollectRawItem.filtered_by))).all())
    assert tags == {"keyword_miss@1", None}


async def test_list_cursor_is_single_pseudo_keyword(session: AsyncSession) -> None:
    spec = get_collector("gx_gov")
    assert spec is not None
    subtask = await _subtask(session, spec=spec, keywords=["补贴", "农机"])
    run = await _run(session, subtask)
    await _execute(
        session,
        run,
        subtask,
        FakeCollector(spec),
        {"*": [[_item("关于农机购置补贴的通知", "http://g/1")], []]},
    )

    rows = list(
        (await session.scalars(select(CollectKeyword).where(CollectKeyword.run_id == run.id))).all()
    )
    assert [row.keyword for row in rows] == ["*"]


async def test_keyword_miss_does_not_trigger_repeat_ratio(session: AsyncSession) -> None:
    """列表型：整页都没命中关键词时，不能因为「非新增」就停止翻页。"""
    spec = get_collector("gx_gov")
    assert spec is not None
    subtask = await _subtask(session, spec=spec, keywords=["补贴"], max_pages=3)
    run = await _run(session, subtask)
    collector = FakeCollector(spec)
    pages = {
        "*": [
            [_item("关于开展冬季病虫害统防统治的通知", "http://g/1")],
            [_item("关于耕地地力保护补贴的通知", "http://g/2")],
            [],
        ]
    }

    stats = await _execute(session, run, subtask, collector, pages)

    assert stats["duplicate"] == 0
    assert stats["persisted"] == 1  # 第 2 页才命中关键词
    assert len(collector.requests) == 3


async def test_price_is_idempotent_per_sample_time(session: AsyncSession) -> None:
    """价格不做内容去重：同采样时刻幂等，不同时刻各留一条。"""
    spec = get_collector("hui_nong")
    assert spec is not None
    subtask = await _subtask(session, spec=spec, keywords=["沃柑"])
    collector = FakeCollector(spec)
    item = ParsedItem(
        source_url="http://h/1",
        title="广西南宁市武鸣区 沃柑",
        published_at=NOW,
        extra={"region": "广西南宁市武鸣区", "variety": "沃柑", "price": 2.43, "unit": "元/斤"},
    )

    first_run = await _run(session, subtask)
    await _execute(session, first_run, subtask, collector, {"*": [[item], []]})
    second_run = await _run(session, subtask)
    stats = await _execute(session, second_run, subtask, collector, {"*": [[item], []]})

    assert stats["new"] == 0
    assert stats["duplicate"] == 1  # 同采样时刻幂等
    assert await session.scalar(select(func.count(GoodsPriceSnapshot.id))) == 1


async def test_empty_page_is_counted_not_silent(session: AsyncSession) -> None:
    """抓到页面但 0 条：要计入 empty_pages 并标终止原因，不能被当成正常有数据。"""
    subtask = await _subtask(session)
    run = await _run(session, subtask)

    stats = await _execute(session, run, subtask, FakeCollector(SEARCH_SPEC), {"补贴": [[]]})

    assert stats["fetched"] == 0
    assert stats["empty_pages"] == 1
    assert stats["terminated_by"] == "empty_page"


async def test_sign_hook_runs_before_fetch(session: AsyncSession) -> None:
    """sign 在 fetch 前调用，结果进入请求；回调拿到的是注入的 fetcher。"""
    order: list[str] = []
    got_fetcher: list[object] = []

    async def signer(target: FetchTarget, fetcher: Any) -> FetchTarget:
        order.append("sign")
        got_fetcher.append(fetcher)
        return replace(target, headers={**target.headers, "X-Signature": "abc"})

    class SigningCollector(FakeCollector):
        async def build_targets(
            self, *, keyword: str, page_cursor: int, params: dict[str, Any]
        ) -> list[FetchTarget]:
            return [FetchTarget(url=f"http://x/{keyword}/{page_cursor}", sign=signer)]

    class RecordingFetcher(FakeFetcher):
        async def fetch(self, target: FetchTarget) -> str:
            order.append("fetch")
            assert target.headers.get("X-Signature") == "abc"
            return target.url

    subtask = await _subtask(session, keywords=["补贴"], max_pages=1)
    run = await _run(session, subtask)
    pages = {"补贴": [[_item("关于农机购置补贴的通知", "http://g/1")], []]}
    fetcher = RecordingFetcher()
    ctx = ExecuteContext(fetcher=fetcher, parser=FakeParser(pages), sleep=_noop, now=lambda: NOW)

    stats = await pipeline.execute_run(session, run, SigningCollector(SEARCH_SPEC), ctx)

    assert stats["fetched"] == 1
    assert order[:2] == ["sign", "fetch"]
    assert got_fetcher == [fetcher]


CURSOR_SPEC = SEARCH_SPEC.model_copy(
    update={"code": "fake_cursor", "pagination_kind": PaginationKind.CURSOR}
)


class _CursorCollector:
    """CURSOR 型假采集器：next_cursor 从预先给的表里取。"""

    def __init__(self, spec: CollectorSpec, next_map: dict[str, str | None]) -> None:
        self.spec = spec
        self.next_map = next_map
        self.requested: list[str] = []

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        self.requested.append(page_cursor)
        return [FetchTarget(url=f"http://c/{keyword}/{page_cursor}")]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return True

    def next_cursor(self, *, page_cursor: str, bodies: list[str]) -> str | None:
        assert bodies
        return self.next_map.get(page_cursor)


class _EchoParser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return [_item(f"条目 {url}", url)]


class _EchoFetcher:
    async def fetch(self, target: FetchTarget) -> str:
        return f"<html>{target.url}</html>"


async def _run_cursor(
    session: AsyncSession,
    *,
    next_map: dict[str, str | None],
    max_pages: int = 10,
) -> tuple[dict[str, Any], _CursorCollector, str]:
    subtask = await _subtask(session, spec=CURSOR_SPEC, keywords=["补贴"], max_pages=max_pages)
    run = await _run(session, subtask)
    collector = _CursorCollector(CURSOR_SPEC, next_map)
    ctx = ExecuteContext(
        fetcher=_EchoFetcher(), parser=_EchoParser(), sleep=lambda _s: _noop(), now=lambda: NOW
    )
    stats = await pipeline.execute_run(session, run, collector, ctx)
    return stats, collector, subtask.id


async def test_cursor_collector_follows_opaque_next_cursor(session: AsyncSession) -> None:
    stats, collector, subtask_id = await _run_cursor(
        session, next_map={"1": "c1", "c1": "c2", "c2": None}
    )

    assert collector.requested == ["1", "c1", "c2"]
    assert stats["terminated_by"] == "no_next"
    assert stats["fetched"] == 3
    keyword = await session.scalar(
        select(CollectKeyword).where(CollectKeyword.subtask_id == subtask_id)
    )
    assert keyword is not None
    assert keyword.page_cursor == "c2"
    assert keyword.pages_fetched == 3


async def test_same_cursor_twice_terminates_cursor_stalled(session: AsyncSession) -> None:
    stats, collector, subtask_id = await _run_cursor(session, next_map={"1": "c2", "c2": "c2"})

    assert collector.requested == ["1", "c2", "c2"]
    assert stats["terminated_by"] == "cursor_stalled"
    keyword = await session.scalar(
        select(CollectKeyword).where(CollectKeyword.subtask_id == subtask_id)
    )
    assert keyword is not None and keyword.pages_fetched == 3


async def test_pages_fetched_enforces_max_pages(session: AsyncSession) -> None:
    stats, collector, subtask_id = await _run_cursor(
        session, next_map={"1": "c2", "c2": "c3"}, max_pages=1
    )

    assert collector.requested == ["1"]
    assert stats["terminated_by"] == "page_limit"
    keyword = await session.scalar(
        select(CollectKeyword).where(CollectKeyword.subtask_id == subtask_id)
    )
    assert keyword is not None and keyword.pages_fetched == 1


async def test_cursor_collector_without_hook_fails_fast(session: AsyncSession) -> None:
    subtask = await _subtask(session, spec=CURSOR_SPEC, keywords=["补贴"])
    run = await _run(session, subtask)

    class _NoHook(FakeCollector):
        pass

    ctx = ExecuteContext(
        fetcher=_EchoFetcher(), parser=_EchoParser(), sleep=lambda _s: _noop(), now=lambda: NOW
    )
    with pytest.raises(RuntimeError, match="next_cursor"):
        await pipeline.execute_run(session, run, _NoHook(CURSOR_SPEC), ctx)


class _EmptyParser:
    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        return []


async def test_cursor_empty_page_still_consults_next_cursor(session: AsyncSession) -> None:
    """CURSOR 状态机里空页可能只是一次子楼请求：空页也要问 next_cursor 再定终止。"""
    subtask = await _subtask(session, spec=CURSOR_SPEC, keywords=["补贴"], max_pages=10)
    run = await _run(session, subtask)
    collector = _CursorCollector(CURSOR_SPEC, {"1": "c2", "c2": None})
    ctx = ExecuteContext(
        fetcher=_EchoFetcher(), parser=_EmptyParser(), sleep=lambda _s: _noop(), now=lambda: NOW,
    )
    stats = await pipeline.execute_run(session, run, collector, ctx)
    assert collector.requested == ["1", "c2"]
    assert stats["terminated_by"] == "empty_page"
    assert stats["empty_pages"] == 2
