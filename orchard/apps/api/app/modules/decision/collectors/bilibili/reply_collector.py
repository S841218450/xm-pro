"""B 站视频评论采集器：BV/aid → 评论主楼 + 子评论，CURSOR 翻页与四态终止。

- 关键词是 BV 号或 aid（一行一个视频）；BV 号经 view 接口解析成 aid（sign 钩子内做，结果缓存）。
- 游标是不透明 JSON 状态：主楼 offset(`o`)、已取回数(`n`)、待抓子楼队列(`q`)、主楼终止原因(`e`)。
- 主楼用 `pagination_str={"offset": next_offset}`；子楼用 `reply/reply?root=&pn=`。
- 终止落四态枚举：source_exhausted/visibility_gap/access_limited/page_limit；子楼任务先于主楼终结。
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ...execution.failures import FailureKind
from ...execution.http_fetcher import FetchError
from ..base import CursorDecision, FetchTarget
from .collector import BASE_HEADERS, BILIBILI_UA
from .reply_spec import REPLY_SPEC

REPLY_URL = "https://api.bilibili.com/x/v2/reply/main"
REPLY_SUB_URL = "https://api.bilibili.com/x/v2/reply/reply"
VIEW_URL = "https://api.bilibili.com/x/web-interface/view"
VIDEO_URL = "https://www.bilibili.com/video/"
BV_RE = re.compile(r"BV[0-9A-Za-z]+")
SUB_PAGE_SIZE = 20


def video_ref(keyword: str) -> str:
    """关键词 → BV 号或纯数字 aid（也接受整条视频链接）。"""
    text = keyword.strip()
    matched = BV_RE.search(text)
    if matched:
        return matched.group(0)
    if text.isdigit():
        return text
    raise ValueError(f"不是 BV 号或 aid：{keyword!r}")


def _referer(ref: str) -> str:
    return f"{VIDEO_URL}{ref}/" if not ref.isdigit() else f"{VIDEO_URL}av{ref}/"


def _empty_state() -> dict[str, Any]:
    return {"o": "", "n": 0, "q": [], "e": ""}


def _decode_state(cursor: str) -> dict[str, Any]:
    if cursor == "1":
        return _empty_state()
    try:
        state = json.loads(cursor)
    except ValueError:
        return _empty_state()
    if not isinstance(state, dict):
        return _empty_state()
    merged = _empty_state()
    merged.update(state)
    return merged


def _encode_state(state: dict[str, Any]) -> str:
    return json.dumps(state, separators=(",", ":"), ensure_ascii=False)


def _sub_tasks(replies: list[Any]) -> list[list[Any]]:
    """rcount 账面数 > 内嵌返回数时才需要翻子楼（内嵌的由解析器直接产出）。"""
    tasks: list[list[Any]] = []
    for row in replies:
        if not isinstance(row, dict) or row.get("rpid") is None:
            continue
        rcount = int(row.get("rcount") or 0)
        inline = len(row.get("replies") or [])
        if rcount > inline:
            tasks.append([str(row["rpid"]), 1])
    return tasks


class BilibiliReplyCollector:
    spec = REPLY_SPEC

    def __init__(self) -> None:
        self._aids: dict[str, str] = {}

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        ref = video_ref(keyword)
        state = _decode_state(page_cursor)
        queue = state.get("q") or []
        if queue:
            root, pn = queue[0]
            query: dict[str, str] = {
                "type": "1",
                "root": str(root),
                "ps": str(SUB_PAGE_SIZE),
                "pn": str(pn),
            }
            url = REPLY_SUB_URL
        else:
            query = {"type": "1", "mode": "3", "ps": "20"}
            if page_cursor == "1":
                query["next"] = "0"
            else:
                offset = str(state.get("o") or "")
                query["pagination_str"] = json.dumps(
                    {"offset": offset}, separators=(",", ":")
                )
            url = REPLY_URL
        if ref.isdigit():
            query["oid"] = ref
        else:
            query["bvid"] = ref  # 由 sign 钩子解析为 oid
        headers = {**BASE_HEADERS, "Referer": _referer(ref)}
        return [
            FetchTarget(url=f"{url}?{urlencode(query)}", headers=headers, sign=self._resolve)
        ]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return True  # 终止由 next_cursor 的 CursorDecision / page_limit 决定

    async def _resolve(self, target: FetchTarget, fetcher: Any) -> FetchTarget:
        """sign 钩子：BV 号先经 view 接口换 aid，再补 oid 参数（同一视频缓存）。"""
        parts = urlsplit(target.url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        bvid = query.pop("bvid", "")
        if not bvid:
            return target
        aid = self._aids.get(bvid)
        if aid is None:
            body = await fetcher.fetch(
                FetchTarget(
                    url=f"{VIEW_URL}?bvid={bvid}",
                    headers={"User-Agent": BILIBILI_UA, "Referer": _referer(bvid)},
                )
            )
            aid = self._parse_aid(body, bvid)
            self._aids[bvid] = aid
        query["oid"] = aid
        new_url = urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
        )
        return replace(target, url=new_url)

    @staticmethod
    def _parse_aid(body: str, bvid: str) -> str:
        try:
            payload = json.loads(body)
        except ValueError as exc:
            raise FetchError(
                "B 站 view 响应不是 JSON", failure_kind=FailureKind.HTTP_ERROR
            ) from exc
        aid = ((payload.get("data") or {}) if isinstance(payload, dict) else {}).get("aid")
        if payload.get("code") != 0 or not aid:
            raise FetchError(
                f"B 站 view 未返回 aid：{bvid}（code={payload.get('code')}）",
                failure_kind=FailureKind.HTTP_ERROR,
            )
        return str(aid)

    def next_cursor(
        self, *, page_cursor: str, bodies: list[str]
    ) -> str | CursorDecision | None:
        """按游标状态分派：有待抓子楼先抓子楼，否则抓主楼下一页。"""
        state = _decode_state(page_cursor)
        if state.get("q"):
            return self._after_sub(state, bodies)
        return self._after_main(state, bodies)

    def _after_main(self, state: dict[str, Any], bodies: list[str]) -> str | CursorDecision:
        payload = _load_ok(bodies)
        if payload is None:
            return CursorDecision(None, "access_limited")
        data = payload.get("data") or {}
        cursor = data.get("cursor") or {}
        replies = data.get("replies") or []
        accessible = int(state.get("n") or 0) + len(replies)
        all_count = int(cursor.get("all_count") or 0)
        next_offset = str((cursor.get("pagination_reply") or {}).get("next_offset") or "")
        tasks = _sub_tasks(replies)

        if cursor.get("is_end"):
            reason = (
                "visibility_gap" if all_count and accessible < all_count else "source_exhausted"
            )
            return _finish_or_queue(tasks, accessible, "", reason)
        if not next_offset:
            return _finish_or_queue(tasks, accessible, "", "source_exhausted")
        if next_offset == str(state.get("o") or ""):
            return CursorDecision(None, "access_limited")
        return _encode_state({"o": next_offset, "n": accessible, "q": tasks, "e": ""})

    def _after_sub(self, state: dict[str, Any], bodies: list[str]) -> str | CursorDecision:
        payload = _load_ok(bodies)
        if payload is None:
            return CursorDecision(None, "access_limited")
        data = payload.get("data") or {}
        page = data.get("page") or {}
        num = int(page.get("num") or 0)
        size = int(page.get("size") or 0)
        count = int(page.get("count") or 0)
        replies = data.get("replies") or []
        queue = [list(item) for item in (state.get("q") or [])]
        if not queue:
            return CursorDecision(None, "access_limited")
        if size > 0 and num * size < count and replies:
            queue[0] = [str(queue[0][0]), num + 1]
            return _encode_state(
                {
                    "o": str(state.get("o") or ""),
                    "n": int(state.get("n") or 0),
                    "q": queue,
                    "e": str(state.get("e") or ""),
                }
            )
        queue.pop(0)
        reason = str(state.get("e") or "")
        if queue:
            return _encode_state(
                {
                    "o": str(state.get("o") or ""),
                    "n": int(state.get("n") or 0),
                    "q": queue,
                    "e": reason,
                }
            )
        if reason:
            return CursorDecision(None, reason)
        return _encode_state(
            {"o": str(state.get("o") or ""), "n": int(state.get("n") or 0), "q": [], "e": ""}
        )


def _finish_or_queue(
    tasks: list[list[Any]], accessible: int, offset: str, reason: str
) -> str | CursorDecision:
    """主楼翻完了但可能还有子楼任务：有则先入游标把它抓完，再落终端原因。"""
    if tasks:
        return _encode_state({"o": offset, "n": accessible, "q": tasks, "e": reason})
    return CursorDecision(None, reason)


def _load_ok(bodies: list[str]) -> dict[str, Any] | None:
    if not bodies:
        return None
    try:
        payload = json.loads(bodies[-1])
    except ValueError:
        return None
    if not isinstance(payload, dict) or payload.get("code") != 0:
        return None
    return payload
