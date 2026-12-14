"""商务预报地方监测：列表只留生产资料、区域从 keyword/标题推断、两级正文句式取价。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector_impl
from app.modules.decision.collectors.mofcom_local.collector import (
    FORM_HEADERS,
    LIST_URL,
    MofcomLocalCollector,
)
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "packages/extractor/fixtures"
LIST_FIXTURE = FIXTURES / "mofcom_local_list.json"
GX_ARTICLE = FIXTURES / "mofcom_gx_article.html"
NN_ARTICLE = FIXTURES / "mofcom_nn_article.html"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_registry_has_impl() -> None:
    assert isinstance(get_collector_impl("mofcom_local"), MofcomLocalCollector)


@needs_node
async def test_list_keeps_only_production_materials() -> None:
    """全国聚合流里农副产品条目丢掉，只留 [生产资料]；区域落到列表条目上。"""
    items = await NodeParser().parse(
        parser_key="mofcom_local_list",
        html=LIST_FIXTURE.read_text(encoding="utf-8"),
        url=LIST_URL,
    )

    assert len(items) == 2
    province, city = items
    assert province.extra["region"] == "广西"
    assert city.extra["region"] == "南宁市"
    assert province.source_url == (
        "https://cif.mofcom.gov.cn/cif/html/market_scanner/2026/12/1797217224824.html"
    )
    assert province.published_at is not None and province.published_at.day == 14


@needs_node
async def test_province_article_pairs_names_and_values() -> None:
    """省级句式「A、B价格分别为 X、Y元/吨」：名称与数值逐个配对，综合价另计。"""
    items = await NodeParser().parse(
        parser_key="mofcom_local_article",
        html=GX_ARTICLE.read_text(encoding="utf-8"),
        url="https://cif.mofcom.gov.cn/cif/html/market_scanner/2026/12/1.html",
    )

    prices = {item.extra["variety"]: item.extra["price"] for item in items}
    assert prices == {"氮肥": 2061.08, "三元复合肥": 3231.69, "化肥": 2646.39}
    assert {item.extra["unit"] for item in items} == {"元/吨"}
    assert {item.extra["category"] for item in items} == {"fertilizer"}
    # 采样取监测期末日：12月6日
    assert items[0].published_at is not None and items[0].published_at.day == 6


@needs_node
async def test_city_article_ignores_oil_and_cement() -> None:
    """市级句式的成品油/水泥同样是「X价格(为)Y元/吨」，必须被品种白名单挡掉。"""
    items = await NodeParser().parse(
        parser_key="mofcom_local_article",
        html=NN_ARTICLE.read_text(encoding="utf-8"),
        url="https://cif.mofcom.gov.cn/cif/html/market_scanner/2026/12/2.html",
    )

    prices = {item.extra["variety"]: item.extra["price"] for item in items}
    assert prices == {"三元复合肥": 4060, "氮肥": 2140, "化肥": 3100}
    assert "成品油批发" not in prices
    assert "汽油批发" not in prices


async def test_build_targets_posts_form() -> None:
    collector = MofcomLocalCollector()

    targets = await collector.build_targets(
        keyword="广西", page_cursor=2, params={"node_id": "nid", "page_size": 50, "max_pages": 3}
    )

    assert len(targets) == 1
    target = targets[0]
    assert target.url == LIST_URL
    assert target.method == "POST"
    assert target.body == "nodeId=nid&pageNo=2&pageSize=50"
    assert target.headers["Content-Type"] == FORM_HEADERS["Content-Type"]
    assert target.headers["Referer"].startswith("https://cif.mofcom.gov.cn/cif/listIndex.fhtml")


async def test_build_targets_stops_at_max_pages() -> None:
    collector = MofcomLocalCollector()

    assert await collector.build_targets(keyword="*", page_cursor=4, params={"max_pages": 3}) == []
    assert collector.has_next(page_cursor=1, page_item_count=50, new_item_count=0) is True
    assert collector.has_next(page_cursor=1, page_item_count=0, new_item_count=0) is False
