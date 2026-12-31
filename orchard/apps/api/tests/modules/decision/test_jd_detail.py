"""B3 京东详情适配器：首页铺垫 → 商品页、解析字段、价格映射（不依赖真实登录）。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector, get_collector_impl
from app.modules.decision.collectors.jd.collector import JdDetailCollector
from app.modules.decision.execution.js_parser import NodeParser
from app.modules.decision.pipeline import ParsedItem
from app.modules.decision.pipeline_persist import _price_values

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/jd_detail.html"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


class _FakeStore:
    def __init__(self) -> None:
        self.calls = 0

    def cookie_header(self, collector_code: str) -> dict[str, str]:
        self.calls += 1
        assert collector_code == "jd_detail"
        return {"pt_key": "k", "pt_pin": "p"}


async def test_build_targets_homepage_then_goods_with_cookies() -> None:
    store = _FakeStore()
    collector = JdDetailCollector(store)  # type: ignore[arg-type]

    targets = await collector.build_targets(
        keyword="*", page_cursor="1", params={"goods_ids": ["100012043978", "100012043979"]}
    )

    assert [target.url for target in targets] == [
        "https://www.jd.com/",
        "https://item.jd.com/100012043978.html",
        "https://item.jd.com/100012043979.html",
    ]
    assert all(target.cookies == {"pt_key": "k", "pt_pin": "p"} for target in targets)
    assert store.calls == 1
    assert collector.has_next(page_cursor="1", page_item_count=2, new_item_count=2) is False
    later = await collector.build_targets(
        keyword="*", page_cursor="2", params={"goods_ids": ["1"]}
    )
    assert later == []


@needs_node
async def test_parse_jd_detail_fixture() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    url = "https://item.jd.com/100012043978.html"
    items = await NodeParser().parse(parser_key="jd_detail", html=html, url=url)

    assert len(items) == 1
    item = items[0]
    assert item.title.startswith("好果丰 复合肥")
    assert item.source_url == url
    assert item.source_name == "京东"
    assert item.published_at is not None
    assert item.extra["price"] == "1299.50"
    assert item.extra["goods_name"] == item.title
    assert item.extra["region"] == "京东" and item.extra["variety"]
    assert item.extra["unit"] == "元/件"
    assert "养分总含量" in (item.extra.get("spec") or "")


@needs_node
async def test_parse_jd_detail_without_price_returns_empty() -> None:
    items = await NodeParser().parse(
        parser_key="jd_detail", html="<html><div class='sku-name'>x</div></html>", url="u"
    )
    assert items == []


@needs_node
async def test_parsed_jd_item_maps_into_price_snapshot() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    url = "https://item.jd.com/100012043978.html"
    parsed = (
        await NodeParser().parse(parser_key="jd_detail", html=html, url=url)
    )[0]
    item = ParsedItem(
        source_url=parsed.source_url,
        title=parsed.title,
        summary=parsed.summary,
        author=parsed.author,
        published_at=parsed.published_at,
        source_name=parsed.source_name,
        extra=parsed.extra,
    )

    values = _price_values("fertilizer", item)

    assert values is not None
    category, region, variety, sample_at, price = values
    assert category == "fertilizer" and region == "京东"
    assert variety.startswith("好果丰 复合肥") and str(price) == "1299.50"
    assert sample_at == item.published_at


def test_registry_has_jd_impl_but_still_disabled() -> None:
    assert isinstance(get_collector_impl("jd_detail"), JdDetailCollector)
    spec = get_collector("jd_detail")
    assert spec is not None and spec.enabled is False
