"""批次 A2：B 站评论 CURSOR 采集器——游标状态、四态终止、BV→aid 与解析。"""

import json
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from app.modules.decision.collectors import FetchTarget, get_collector
from app.modules.decision.collectors.base import CursorDecision, PaginationKind
from app.modules.decision.collectors.bilibili.reply_collector import BilibiliReplyCollector
from app.modules.decision.execution.js_parser import NodeParser
from app.modules.decision.execution.request import prepare_target

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/bilibili_reply.json"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")
AID = "117739196784378"
BVID = "BV1AYC3zaEBt"


def _body(*, next_offset: str = "", is_end: bool = False, all_count: int = 100, n: int = 20) -> str:
    return json.dumps(
        {
            "code": 0,
            "data": {
                "cursor": {
                    "is_end": is_end,
                    "all_count": all_count,
                    "pagination_reply": {"next_offset": next_offset},
                },
                "replies": [{"rpid": 1000 + index} for index in range(n)],
            },
        }
    )


class _ViewFetcher:
    def __init__(self) -> None:
        self.urls: list[str] = []

    async def fetch(self, target: FetchTarget) -> str:
        self.urls.append(target.url)
        return json.dumps({"code": 0, "data": {"aid": int(AID), "bvid": BVID}})


async def test_first_page_target_uses_aid_and_next_zero() -> None:
    target = (
        await BilibiliReplyCollector().build_targets(keyword=AID, page_cursor="1", params={})
    )[0]
    query = parse_qs(urlsplit(target.url).query)

    assert query["type"] == ["1"]
    assert query["mode"] == ["3"]
    assert query["ps"] == ["20"]
    assert query["oid"] == [AID]
    assert query["next"] == ["0"]
    assert "pagination_str" not in query
    assert target.sign is not None
    assert target.headers["Referer"] == f"https://www.bilibili.com/video/av{AID}/"


async def test_next_cursor_state_builds_pagination_str() -> None:
    state = json.dumps({"o": "OFFSET-1", "n": 20}, separators=(",", ":"))
    target = (
        await BilibiliReplyCollector().build_targets(keyword=AID, page_cursor=state, params={})
    )[0]
    query = parse_qs(urlsplit(target.url).query)

    assert "next" not in query
    assert json.loads(query["pagination_str"][0]) == {"offset": "OFFSET-1"}


async def test_bv_keyword_resolves_aid_via_view_and_caches() -> None:
    fetcher = _ViewFetcher()
    collector = BilibiliReplyCollector()
    target = (
        await collector.build_targets(
            keyword=f"https://www.bilibili.com/video/{BVID}/", page_cursor="1", params={}
        )
    )[0]
    assert "bvid" in parse_qs(urlsplit(target.url).query)

    signed = await prepare_target(target, fetcher)
    query = parse_qs(urlsplit(signed.url).query)
    assert query["oid"] == [AID]
    assert "bvid" not in query
    assert len(fetcher.urls) == 1 and BVID in fetcher.urls[0]

    signed_again = await prepare_target(target, fetcher)
    assert parse_qs(urlsplit(signed_again.url).query)["oid"] == [AID]
    assert len(fetcher.urls) == 1  # 同一 BV 的 aid 已缓存


def test_next_cursor_carries_accessible_count() -> None:
    collector = BilibiliReplyCollector()

    first = collector.next_cursor(page_cursor="1", bodies=[_body(next_offset="OFF1", n=20)])
    assert isinstance(first, str) and json.loads(first) == {"o": "OFF1", "n": 20}

    second = collector.next_cursor(
        page_cursor=first, bodies=[_body(next_offset="OFF2", n=20)]
    )
    assert isinstance(second, str) and json.loads(second) == {"o": "OFF2", "n": 40}


def test_four_state_termination_reasons() -> None:
    collector = BilibiliReplyCollector()
    state = json.dumps({"o": "OFF1", "n": 20})

    exhausted = collector.next_cursor(
        page_cursor=state, bodies=[_body(is_end=True, all_count=40, n=20)]
    )
    assert exhausted == CursorDecision(None, "source_exhausted")

    gap = collector.next_cursor(
        page_cursor=state, bodies=[_body(is_end=True, all_count=100, n=20)]
    )
    assert gap == CursorDecision(None, "visibility_gap")

    stalled = collector.next_cursor(
        page_cursor=state, bodies=[_body(next_offset="OFF1", n=20)]
    )
    assert stalled == CursorDecision(None, "access_limited")

    risk = collector.next_cursor(
        page_cursor=state, bodies=[json.dumps({"code": -412, "message": "risk control"})]
    )
    assert risk == CursorDecision(None, "access_limited")


def test_page_limit_mapping_for_cursor_collector() -> None:
    from app.modules.decision.pipeline import _next_cursor

    class _StopCollector:
        spec = get_collector("bilibili_reply")

        def next_cursor(self, *, page_cursor, bodies):  # noqa: ANN001
            return CursorDecision(None, "visibility_gap")

    assert _next_cursor(_StopCollector(), page_cursor="x", bodies=[]) == (None, "visibility_gap")
    assert get_collector("bilibili_reply").pagination_kind is PaginationKind.CURSOR


@needs_node
async def test_parse_reply_fixture() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    items = await NodeParser().parse(
        parser_key="bilibili_reply",
        html=html,
        url=f"https://api.bilibili.com/x/v2/reply/main?type=1&oid={AID}&mode=3&ps=20&next=0",
    )

    assert len(items) == 3
    first = items[0]
    assert first.source_url.startswith(f"https://www.bilibili.com/video/av{AID}?comment_id=")
    assert 0 < len(first.title) <= 80
    assert first.summary is not None and len(first.summary) <= 300
    assert first.author
    assert first.published_at is not None
    assert first.extra["rpid"]
    assert "like" in first.extra and "rcount" in first.extra
