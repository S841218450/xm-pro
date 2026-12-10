"""Node 桥测试：真跑 packages/extractor 的 JS 解析器（无 Node 时跳过）。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.execution.js_parser import (
    NodeParser,
    ParserError,
    ParserUnavailable,
    default_runner,
)

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURE = REPO_ROOT / "packages" / "extractor" / "fixtures" / "gov_list.shtml"
PAGE_URL = "http://nynct.gxzf.gov.cn/zwgk/tzgg/index.shtml"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_runner_path_resolves() -> None:
    assert default_runner().name == "run_parser.mjs"


@needs_node
async def test_gov_trs_golden() -> None:
    """固定样本 → 4 条（无链接的 li 被丢弃，相对链接补全，中文与点号日期都能解析）。"""
    html = FIXTURE.read_text(encoding="utf-8")

    items = await NodeParser().parse(parser_key="gov_trs", html=html, url=PAGE_URL)

    assert len(items) == 4
    first = items[0]
    assert first.title == "关于做好2027年耕地地力保护补贴工作的通知"
    assert first.source_url.endswith("/zwgk/tzgg/t20261210_12345.shtml")
    assert first.source_name == "nynct.gxzf.gov.cn"
    assert first.published_at is not None and first.published_at.year == 2026
    assert items[2].published_at is not None and items[2].published_at.month == 11
    # 真实 TRS 用点号分隔日期（2026.12.08），回归覆盖
    assert items[3].published_at is not None and items[3].published_at.day == 8


@needs_node
async def test_unknown_parser_key_raises() -> None:
    with pytest.raises(ParserError):
        await NodeParser().parse(parser_key="nope", html="<ul></ul>", url=PAGE_URL)


async def test_missing_node_raises_unavailable() -> None:
    with pytest.raises(ParserUnavailable):
        await NodeParser(node_binary="definitely-not-node-xyz").parse(
            parser_key="gov_trs", html="<ul></ul>", url=PAGE_URL
        )
