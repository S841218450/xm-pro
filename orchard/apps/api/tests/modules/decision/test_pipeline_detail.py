"""两段式（列表→详情）补抓：表格型一页多行扇出、单条失败降级、被封禁必须上抛。"""

from datetime import UTC, datetime

import pytest

from app.modules.decision.collectors.base import PACING, RiskLevel
from app.modules.decision.execution.details import (
    DETAIL_LIMIT_PER_PAGE,
    _enrich_details,
    _merge_detail,
)
from app.modules.decision.execution.http_fetcher import FetchBlocked, FetchError
from app.modules.decision.pipeline import ExecuteContext, ParsedItem

pytestmark = pytest.mark.asyncio
NOW = datetime(2026, 12, 14, tzinfo=UTC)
PACING_LOW = PACING[RiskLevel.LOW]


class StubFetcher:
    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.urls: list[str] = []

    async def fetch(self, target: object) -> str:
        self.urls.append(getattr(target, "url", ""))
        if self.error is not None:
            raise self.error
        return "<html/>"


class StubParser:
    """详情页固定产出多条（模拟旬报正文一张表 5 行）。"""

    def __init__(self, rows: int = 5) -> None:
        self.rows = rows
        self.keys: list[str] = []

    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        self.keys.append(parser_key)
        return [
            ParsedItem(source_url="", title=f"item-{i}", extra={"price": i, "region": "全国"})
            for i in range(self.rows)
        ]


async def _noop(_seconds: float) -> None:
    return None


def _ctx(fetcher: StubFetcher, parser: StubParser) -> ExecuteContext:
    return ExecuteContext(fetcher=fetcher, parser=parser, sleep=_noop, now=lambda: NOW)


async def test_one_list_row_fans_out_to_many_price_rows() -> None:
    """一张列表条目（旬报正文链接）→ 5 条价格行，标签字段沿用列表条目。"""
    fetcher = StubFetcher()
    parser = StubParser(rows=5)
    list_item = ParsedItem(source_url="http://x/a.html", title="旬报", published_at=NOW)

    enriched = await _enrich_details(
        [list_item], "stats_agri_table", _ctx(fetcher, parser), PACING_LOW
    )

    assert len(enriched) == 5
    assert [item.extra["price"] for item in enriched] == [0, 1, 2, 3, 4]
    assert {item.extra["region"] for item in enriched} == {"全国"}
    assert enriched[0].published_at == NOW  # 详情没给日期时沿用列表
    assert enriched[0].source_url == "http://x/a.html"


async def test_detail_failure_keeps_list_item() -> None:
    """单条详情 404：保留列表条目（价格缺失由落库层记「不完整」），不拖垮整轮。"""
    fetcher = StubFetcher(error=FetchError("404"))
    list_item = ParsedItem(source_url="http://x/a.html", title="旬报", published_at=NOW)

    enriched = await _enrich_details(
        [list_item], "stats_agri_table", _ctx(fetcher, StubParser()), PACING_LOW
    )

    assert enriched == [list_item]


async def test_blocked_detail_propagates() -> None:
    """被封禁必须上抛，否则会绕过平台冷却。"""
    fetcher = StubFetcher(error=FetchBlocked("403", status=403))
    list_item = ParsedItem(source_url="http://x/a.html", title="旬报")

    with pytest.raises(FetchBlocked):
        await _enrich_details(
            [list_item], "stats_agri_table", _ctx(fetcher, StubParser()), PACING_LOW
        )


async def test_detail_limit_caps_requests() -> None:
    """单页最多补抓 DETAIL_LIMIT_PER_PAGE 条，其余留到下一轮。"""
    fetcher = StubFetcher()
    parser = StubParser(rows=1)
    items = [ParsedItem(source_url=f"http://x/{i}.html", title=f"t{i}") for i in range(30)]

    enriched = await _enrich_details(items, "stats_agri_table", _ctx(fetcher, parser), PACING_LOW)

    assert len(fetcher.urls) == DETAIL_LIMIT_PER_PAGE
    assert len(enriched) == 30  # 未补抓的条目原样保留，不丢数据


def test_merge_prefers_detail_fields() -> None:
    list_item = ParsedItem(source_url="http://x/a.html", title="列表标题", summary="列表摘要")
    detail = ParsedItem(source_url="", title="详情标题", extra={"price": 1})

    merged = _merge_detail(list_item, detail)

    assert merged.title == "详情标题"
    assert merged.summary == "列表摘要"  # 详情没给摘要时沿用列表
    assert merged.source_url == "http://x/a.html"
    assert merged.extra["price"] == 1
