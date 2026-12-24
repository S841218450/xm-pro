"""统计局旬报：列表页挑旬报、正文表格抽农资 5 行、翻页与参数校验。"""

import shutil
from pathlib import Path

import pytest

from app.core.http.error_codes import COLLECT_FIELD_INVALID
from app.core.http.exceptions import BizError
from app.modules.decision.collectors import get_collector_impl, validate_subtask
from app.modules.decision.collectors.stats_agri_input.collector import (
    StatsAgriCollector,
    page_url,
)
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
LIST_FIXTURE = REPO_ROOT / "packages/extractor/fixtures/stats_list.html"
ARTICLE_FIXTURE = REPO_ROOT / "packages/extractor/fixtures/stats_agri_article.html"
LIST_URL = "https://www.stats.gov.cn/sj/zxfb/"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_registry_has_impl() -> None:
    assert isinstance(get_collector_impl("stats_agri_input"), StatsAgriCollector)


@needs_node
async def test_list_parser_picks_only_xunbao() -> None:
    """发布流里混着粮食产量公告等无关条目，只留标题含「流通领域重要生产资料」的。"""
    items = await NodeParser().parse(
        parser_key="stats_list", html=LIST_FIXTURE.read_text(encoding="utf-8"), url=LIST_URL
    )

    assert len(items) == 2
    assert items[0].title == "2026年12月上旬流通领域重要生产资料市场价格变动情况"
    assert items[0].source_url == "https://www.stats.gov.cn/sj/zxfb/202612/t20261214_1966062.html"
    assert items[0].published_at is not None and items[0].published_at.day == 14


@needs_node
async def test_article_parser_extracts_agri_inputs() -> None:
    """只取「八、农业生产资料」的 5 行；玉米/橡胶等非农资行丢弃。"""
    url = "https://www.stats.gov.cn/sj/zxfb/202612/t20261214_1966062.html"
    items = await NodeParser().parse(
        parser_key="stats_agri_table", html=ARTICLE_FIXTURE.read_text(encoding="utf-8"), url=url
    )

    varieties = [item.extra["variety"] for item in items]
    assert varieties == ["尿素", "磷肥", "钾肥", "复合肥", "草甘膦"]

    urea = items[0]
    assert urea.extra["price"] == 1776.9
    assert urea.extra["unit"] == "元/吨"
    assert urea.extra["category"] == "fertilizer"
    assert urea.extra["region"] == "全国"
    assert urea.extra["spec"] == "尿素（中小颗粒）"
    # 旬末日采样：上旬 → 10 日
    assert urea.published_at is not None and urea.published_at.day == 10

    glyphosate = items[-1]
    assert glyphosate.extra["category"] == "pesticide"


@needs_node
async def test_article_parser_returns_empty_without_period() -> None:
    """没有旬期就无法定采样时间：宁可不入库，也不要写一条时间错误的价格。"""
    items = await NodeParser().parse(
        parser_key="stats_agri_table", html="<table><tr><td>尿素</td></tr></table>", url=LIST_URL
    )

    assert items == []


def test_page_url_rule() -> None:
    assert page_url(LIST_URL, 1) == ["https://www.stats.gov.cn/sj/zxfb/"]
    assert page_url(LIST_URL.rstrip("/"), 2) == ["https://www.stats.gov.cn/sj/zxfb/index_1.html"]
    assert page_url(LIST_URL, 3) == ["https://www.stats.gov.cn/sj/zxfb/index_2.html"]


async def test_build_targets_and_has_next() -> None:
    collector = StatsAgriCollector()
    params = {"list_urls": [LIST_URL, "https://www.stats.gov.cn/sj/zxfb2/"]}

    pages = await collector.build_targets(keyword="*", page_cursor=2, params=params)

    assert [t.url for t in pages] == [
        "https://www.stats.gov.cn/sj/zxfb/index_1.html",
        "https://www.stats.gov.cn/sj/zxfb2/index_1.html",
    ]
    assert collector.has_next(page_cursor=2, page_item_count=1, new_item_count=0) is True


def test_validate_subtask_requires_price_fields() -> None:
    """缺 sample_date 就没法落时序表，必须被字段校验挡下。"""
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="stats_agri_input",
            params={"list_urls": [LIST_URL]},
            fields=["variety", "price"],
            keywords=[],
        )

    assert exc.value.code == COLLECT_FIELD_INVALID
