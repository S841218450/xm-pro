"""200 指数：平行数组 JSON 解析、单页语义与默认参数。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector_impl, validate_subtask
from app.modules.decision.collectors.moa_index.collector import MoaIndexCollector
from app.modules.decision.collectors.moa_index.spec import SPEC
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/moa_200zs.json"
API_URL = "http://zdscxx.moa.gov.cn:8080/nyb/200zs"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_registry_has_impl() -> None:
    assert isinstance(get_collector_impl("moa_index"), MoaIndexCollector)


@needs_node
async def test_parse_parallel_arrays() -> None:
    items = await NodeParser().parse(
        parser_key="moa_200zs", html=FIXTURE.read_text(encoding="utf-8"), url=API_URL
    )

    assert len(items) == 4
    first = items[0]
    assert first.extra["variety"] == "农产品批发价格200"  # 去掉「指数」后缀，跨期命名稳定
    assert first.extra["price"] == 114.81
    assert first.extra["unit"] == "点"
    assert first.extra["category"] == "index"
    assert first.published_at is not None and first.published_at.day == 11


@needs_node
async def test_non_json_returns_empty() -> None:
    """被拦/改版返回 HTML 时解析 0 条，由 pipeline 记空页并触发熔断，而不是抛错重试。"""
    items = await NodeParser().parse(
        parser_key="moa_200zs", html="<html>blocked</html>", url=API_URL
    )

    assert items == []


async def test_single_page_semantics() -> None:
    collector = MoaIndexCollector()

    first = await collector.build_targets(keyword="*", page_cursor=1, params={})
    second = await collector.build_targets(keyword="*", page_cursor=2, params={})

    assert [t.url for t in first] == [API_URL]
    assert second == []
    assert collector.has_next(page_cursor=1, page_item_count=4, new_item_count=4) is False


def test_default_params_validated() -> None:
    config = validate_subtask(
        collector_code="moa_index",
        params=None,
        fields=list(SPEC.required_fields),
        keywords=[],
    )

    assert config.params["url"] == API_URL
    assert config.daily_item_cap == 0  # LOW 档不限条目
