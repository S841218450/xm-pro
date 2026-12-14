"""政务采集器实现测试：翻页 URL 约定、多站点、注册状态。"""

import pytest

from app.modules.decision.collectors import get_collector, get_collector_impl
from app.modules.decision.collectors.gov.collector import GovCollector

pytestmark = pytest.mark.asyncio


async def test_registry_has_impl() -> None:
    impl = get_collector_impl("gx_gov")

    assert isinstance(impl, GovCollector)
    assert get_collector("gx_gov") is impl.spec


async def test_trs_paging_urls() -> None:
    collector = GovCollector()
    params = {"sites": ["http://nynct.gxzf.gov.cn/zwgk/tzgg/"]}

    first = await collector.build_targets(keyword="*", page_cursor=1, params=params)
    second = await collector.build_targets(keyword="*", page_cursor=2, params=params)

    assert [t.url for t in first] == ["http://nynct.gxzf.gov.cn/zwgk/tzgg/index.shtml"]
    assert [t.url for t in second] == ["http://nynct.gxzf.gov.cn/zwgk/tzgg/index_1.shtml"]


async def test_multiple_sites_in_one_page() -> None:
    collector = GovCollector()
    params = {"sites": ["http://a.gov.cn/list", "http://b.gov.cn/list/"]}

    targets = await collector.build_targets(keyword="*", page_cursor=1, params=params)

    assert [t.url for t in targets] == [
        "http://a.gov.cn/list/index.shtml",
        "http://b.gov.cn/list/index.shtml",
    ]


async def test_has_next_follows_item_count() -> None:
    collector = GovCollector()

    assert collector.has_next(page_cursor=1, page_item_count=10, new_item_count=3) is True
    assert collector.has_next(page_cursor=2, page_item_count=0, new_item_count=0) is False


async def test_index_name_switches_paging_extension() -> None:
    """站群文件名不统一：青秀区是 index.html（index.shtml 实测 404），翻页同扩展名推导。"""
    collector = GovCollector()
    params = {
        "sites": ["http://www.qingxiu.gov.cn/yaowen/lddt/"],
        "index_name": "index.html",
    }

    first = await collector.build_targets(keyword="*", page_cursor=1, params=params)
    second = await collector.build_targets(keyword="*", page_cursor=2, params=params)

    assert [t.url for t in first] == ["http://www.qingxiu.gov.cn/yaowen/lddt/index.html"]
    assert [t.url for t in second] == ["http://www.qingxiu.gov.cn/yaowen/lddt/index_1.html"]


async def test_index_name_defaults_to_shtml() -> None:
    collector = GovCollector()

    targets = await collector.build_targets(
        keyword="*", page_cursor=3, params={"sites": ["http://a.gov.cn/x"]}
    )

    assert [t.url for t in targets] == ["http://a.gov.cn/x/index_2.shtml"]
