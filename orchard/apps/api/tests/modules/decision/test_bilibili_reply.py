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
    assert isinstance(first, str)
    first_state = json.loads(first)
    assert first_state["o"] == "OFF1" and first_state["n"] == 20
    assert first_state["q"] == [] and first_state["e"] == ""

    second = collector.next_cursor(
        page_cursor=first, bodies=[_body(next_offset="OFF2", n=20)]
    )
    assert isinstance(second, str)
    second_state = json.loads(second)
    assert second_state["o"] == "OFF2" and second_state["n"] == 40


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


# ---- A2b 子评论（内嵌子楼 + 子楼翻页状态） ----

_INLINE = [{"rpid": 1, "rcount": 0, "replies": [], "content": {"message": "内嵌子评论一"}}]


def _main_body_with_sub(*, is_end: bool = False, all_count: int = 100) -> str:
    return json.dumps(
        {
            "code": 0,
            "data": {
                "cursor": {
                    "is_end": is_end,
                    "all_count": all_count,
                    "pagination_reply": {"next_offset": "OFF2"},
                },
                "replies": [
                    {"rpid": 111, "rcount": 23, "replies": _INLINE},
                    {"rpid": 222, "rcount": 1, "replies": [{"rpid": 3}]},
                ],
            },
        }
    )


def _sub_body(*, num: int, count: int = 23, n: int = 20) -> str:
    return json.dumps(
        {
            "code": 0,
            "data": {
                "page": {"num": num, "size": 20, "count": count},
                "replies": [{"rpid": 5000 + num * 100 + index} for index in range(n)],
            },
        }
    )


async def test_subreply_queue_fetches_before_next_main_page() -> None:
    collector = BilibiliReplyCollector()
    state = collector.next_cursor(page_cursor="1", bodies=[_main_body_with_sub()])
    assert isinstance(state, str)
    parsed = json.loads(state)
    assert parsed["o"] == "OFF2"
    assert parsed["n"] == 2
    assert parsed["q"] == [["111", 1]]  # rcount 23 > 内嵌 1；222 rcount==内嵌 不算
    assert parsed["e"] == ""

    target = (await collector.build_targets(keyword=AID, page_cursor=state, params={}))[0]
    query = parse_qs(urlsplit(target.url).query)
    assert "/x/v2/reply/reply" in target.url
    assert query["root"] == ["111"] and query["pn"] == ["1"]
    assert query["oid"] == [AID]

    after_page1 = collector.next_cursor(page_cursor=state, bodies=[_sub_body(num=1)])
    assert isinstance(after_page1, str)
    state1 = json.loads(after_page1)
    assert state1["q"] == [["111", 2]]

    after_page2 = collector.next_cursor(
        page_cursor=after_page1, bodies=[_sub_body(num=2, n=3)]
    )
    assert isinstance(after_page2, str)
    state2 = json.loads(after_page2)
    assert state2["q"] == []
    assert state2["o"] == "OFF2" and state2["n"] == 2 and state2["e"] == ""

    next_main = (await collector.build_targets(keyword=AID, page_cursor=after_page2, params={}))[0]
    assert "/x/v2/reply/main" in next_main.url
    assert json.loads(parse_qs(urlsplit(next_main.url).query)["pagination_str"][0]) == {
        "offset": "OFF2"
    }


async def test_main_end_defers_terminal_until_subreply_done() -> None:
    collector = BilibiliReplyCollector()
    body = _main_body_with_sub(is_end=True, all_count=5)
    state = collector.next_cursor(page_cursor="1", bodies=[body])
    assert isinstance(state, str)
    parsed = json.loads(state)
    assert parsed["e"] == "visibility_gap" and parsed["q"] == [["111", 1]]

    # 子楼 page1（count=3 < 20）即抓完 → 才落主楼的 visibility_gap
    sub = json.dumps(
        {"code": 0, "data": {"page": {"num": 1, "size": 20, "count": 3}, "replies": [{"rpid": 1}]}}
    )
    final = collector.next_cursor(page_cursor=state, bodies=[sub])
    assert final == CursorDecision(None, "visibility_gap")


@needs_node
async def test_parse_includes_inline_child_comments() -> None:
    html = json.dumps(
        {
            "code": 0,
            "data": {
                "replies": [
                    {
                        "rpid": 111,
                        "rcount": 1,
                        "ctime": 1700000000,
                        "like": 3,
                        "member": {"uname": "主楼作者"},
                        "content": {"message": "主楼评论内容够长足够长"},
                        "replies": [
                            {
                                "rpid": 222,
                                "root": 111,
                                "rcount": 0,
                                "ctime": 1700000001,
                                "like": 0,
                                "member": {"uname": "回复者"},
                                "content": {"message": "内嵌子评论内容"},
                            }
                        ],
                    }
                ]
            },
        }
    )
    items = await NodeParser().parse(
        parser_key="bilibili_reply", html=html, url=f"https://api.bilibili.com/x/v2/reply/main?oid={AID}"
    )
    assert [item.extra["rpid"] for item in items] == ["111", "222"]
    assert items[1].author == "回复者"
    assert items[1].extra["root"] == "111"
