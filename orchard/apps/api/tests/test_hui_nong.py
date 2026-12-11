"""惠农网采集器测试：真实标记样本解析 + 翻页 URL 规则。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector_impl
from app.modules.decision.collectors.hui_nong.collector import HuiNongCollector, page_url
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/huinong_list.html"
PAGE_URL = "https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_registry_has_impl() -> None:
    assert isinstance(get_collector_impl("hui_nong"), HuiNongCollector)


@needs_node
async def test_golden_parse_from_real_markup() -> None:
    """真实 SSR 标记：3 条有效行，无链接的占位行被丢弃。"""
    html = FIXTURE.read_text(encoding="utf-8")

    items = await NodeParser().parse(parser_key="hui_nong_list", html=html, url=PAGE_URL)

    assert len(items) == 3
    first = items[0]
    assert first.title == "江西赣州市瑞金市 松树菌"
    assert first.extra["region"] == "江西赣州市瑞金市"
    assert first.extra["variety"] == "松树菌"
    assert first.extra["price"] == 46.75
    assert first.extra["unit"] == "元/斤"
    assert first.published_at is not None and first.published_at.day == 10
    assert first.source_url.endswith("/hangqing/cd-2000144-0-0-2462/")


@needs_node
async def test_wumings_orange_row() -> None:
    items = await NodeParser().parse(
        parser_key="hui_nong_list", html=FIXTURE.read_text(encoding="utf-8"), url=PAGE_URL
    )
    orange = next(item for item in items if item.extra["variety"] == "沃柑")

    assert orange.extra["region"] == "广西南宁市武鸣区"
    assert orange.extra["price"] == 2.43


def test_page_url_template() -> None:
    assert page_url("https://x.com/list-0-0-0-0-0-1/", 1) == ["https://x.com/list-0-0-0-0-0-1/"]
    assert page_url("https://x.com/list-0-0-0-0-0-1/", 3) == ["https://x.com/list-0-0-0-0-0-3/"]
    assert page_url("https://x.com/list?p={page}", 2) == ["https://x.com/list?p=2"]
    assert page_url("https://x.com/flat-list", 2) == []  # 无翻页规律：第 2 页起停止


async def test_build_targets_multi_urls() -> None:
    collector = HuiNongCollector()
    params = {
        "list_urls": [
            "https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/",
            "https://www.cnhnb.com/hangqing/cdlist-0-11-0-0-0-1/",
        ]
    }

    page2 = await collector.build_targets(keyword="*", page_cursor=2, params=params)

    assert [t.url for t in page2] == [
        "https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-2/",
        "https://www.cnhnb.com/hangqing/cdlist-0-11-0-0-0-2/",
    ]
