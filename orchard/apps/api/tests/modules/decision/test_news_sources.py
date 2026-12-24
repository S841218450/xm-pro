"""前沿资讯三源：农业农村部政策、中国农业农村信息网、中国农科院要闻。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector_impl
from app.modules.decision.collectors.agri_info.collector import AgriInfoCollector, page_url
from app.modules.decision.collectors.caas_news.collector import CaasNewsCollector
from app.modules.decision.collectors.moa_gov.collector import MoaGovCollector
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
FIXTURES = REPO_ROOT / "packages/extractor/fixtures"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


async def _parse(parser_key: str, fixture: str, url: str):
    return await NodeParser().parse(
        parser_key=parser_key, html=(FIXTURES / fixture).read_text(encoding="utf-8"), url=url
    )


def test_registry_has_impls() -> None:
    assert isinstance(get_collector_impl("moa_gov"), MoaGovCollector)
    assert isinstance(get_collector_impl("agri_info"), AgriInfoCollector)
    assert isinstance(get_collector_impl("caas_news"), CaasNewsCollector)


@needs_node
async def test_moa_handles_items_without_title_attr() -> None:
    """政策法规页的 a 不带 title 属性，标题要回退到标签内文字；导航 li 靠「无日期」过滤。"""
    items = await _parse("moa_list", "moa_list.html", "https://www.moa.gov.cn/gk/zcfg/")

    titles = [item.title for item in items]
    assert titles == [
        "12月11日：“农产品批发价格200指数”比昨天上升0.18个点",
        "农业农村部召开党组会议 传达学习中央经济工作会议精神",
        "中华人民共和国农业农村部令 2026年第6号",
    ]
    assert items[2].published_at is not None and items[2].published_at.day == 11
    assert all(item.source_url.startswith("https://www.moa.gov.cn/") for item in items)


@needs_node
async def test_agri_list_and_relative_urls() -> None:
    items = await _parse("agri_list", "agri_list.html", "http://www.agri.cn/zx/zxfb/")

    assert [item.title for item in items] == [
        "12月11日：“农产品批发价格200指数”比昨天上升0.18个点",
        "冬季设施蔬菜生产技术指导意见发布",
    ]
    assert items[0].source_url == "http://www.agri.cn/zx/zxfb/202612/t20261211_8890048.htm"
    assert items[1].published_at is not None and items[1].published_at.day == 10


@needs_node
async def test_caas_date_from_inline_script() -> None:
    """农科院 URL 里没有日期，发布日期来自列表行内 `date = '2026-12-11T18:44'`。"""
    items = await _parse(
        "caas_list", "caas_list.html", "https://www.caas.cn/xwzx/nkyw/index.htm"
    )

    assert len(items) == 2
    assert items[0].title == "盐碱地综合利用国家技术创新中心共建领导小组第三次会议在济南召开"
    assert items[0].source_url == (
        "https://www.caas.cn/xwzx/nkyw/23b28a52fa1e4183b3d232cdf28fc104.htm"
    )
    assert items[0].published_at is not None and items[0].published_at.day == 11


def test_single_page_collectors_stop_after_first() -> None:
    for collector in (MoaGovCollector(), CaasNewsCollector()):
        assert collector.has_next(page_cursor=1, page_item_count=5, new_item_count=5) is False


async def test_agri_pagination_rule() -> None:
    collector = AgriInfoCollector()

    first = await collector.build_targets(keyword="*", page_cursor=1, params={})
    second = await collector.build_targets(keyword="*", page_cursor=2, params={})

    assert first[0].url == "http://www.agri.cn/zx/zxfb/"
    assert second[0].url == "http://www.agri.cn/zx/zxfb/index_1.htm"
    assert page_url("http://www.agri.cn/zx/zxfb", 3) == "http://www.agri.cn/zx/zxfb/index_2.htm"
    assert collector.has_next(page_cursor=2, page_item_count=10, new_item_count=0) is True


@needs_node
async def test_fert_list_extracts_titles_and_dates() -> None:
    """中肥网单页 21 条、无翻页；只取标题与日期（详情是 VIP 控制器）。"""
    items = await _parse("fert_list", "fert_list.html", "https://www.fert.cn/11002/")

    assert [item.title for item in items] == [
        "【中肥网】12月第二周钾肥市场周报",
        "【中肥网】12月第二周尿素市场周报",
        "【中肥网】12月10日尿素日报",
    ]
    assert items[0].source_url == "https://www.fert.cn/huafei_vipController.htm?newsid=5811140"
    assert items[2].published_at is not None and items[2].published_at.day == 10


def test_fert_collector_single_page() -> None:
    from app.modules.decision.collectors.fert_news.collector import FertNewsCollector

    collector = FertNewsCollector()
    assert collector.has_next(page_cursor=1, page_item_count=21, new_item_count=3) is False
