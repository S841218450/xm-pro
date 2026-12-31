"""B 站视频评论采集器：BV/aid → 评论主楼，CURSOR 翻页与四态终止。

- 关键词是 BV 号或 aid（一行一个视频）；BV 号经 view 接口解析成 aid（sign 钩子内做，结果缓存）。
- 翻页用 `pagination_str={"offset": next_offset}` 不透明游标；游标里同时带「已取回评论数」，
  用于 is_end 时区分 source_exhausted 与 visibility_gap（账面 all_count 大于可访问数）。
- 子评论暂不在本采集器范围（A2b）。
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
VIEW_URL = "https://api.bilibili.com/x/web-interface/view"
VIDEO_URL = "https://www.bilibili.com/video/"
BV_RE = re.compile(r"BV[0-9A-Za-z]+")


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


def _decode_state(cursor: str) -> dict[str, Any]:
    if cursor == "1":
        return {"o": None, "n": 0}
    try:
        state = json.loads(cursor)
    except ValueError:
        return {"o": None, "n": 0}
    return state if isinstance(state, dict) else {"o": None, "n": 0}


class BilibiliReplyCollector:
    spec = REPLY_SPEC

    def __init__(self) -> None:
        self._aids: dict[str, str] = {}

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        ref = video_ref(keyword)
        query: dict[str, str] = {"type": "1", "mode": "3", "ps": "20"}
        if ref.isdigit():
            query["oid"] = ref
        else:
            query["bvid"] = ref  # 由 sign 钩子解析为 oid
        if page_cursor == "1":
            query["next"] = "0"
        else:
            offset = str(_decode_state(page_cursor).get("o") or "")
            query["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
        url = f"{REPLY_URL}?{urlencode(query)}"
        headers = {**BASE_HEADERS, "Referer": _referer(ref)}
        return [FetchTarget(url=url, headers=headers, sign=self._resolve)]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return True  # 终止由 next_cursor 的 CursorDecision / 页数上限决定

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
        """从 reply/main 响应推出下一游标；终止落四态枚举之一。"""
        if not bodies:
            return CursorDecision(None, "access_limited")
        try:
            payload = json.loads(bodies[-1])
        except ValueError:
            return CursorDecision(None, "access_limited")
        if not isinstance(payload, dict) or payload.get("code") != 0:
            return CursorDecision(None, "access_limited")
        data = payload.get("data") or {}
        cursor = data.get("cursor") or {}
        replies = data.get("replies") or []
        state = _decode_state(page_cursor)
        accessible = int(state.get("n") or 0) + len(replies)
        all_count = int(cursor.get("all_count") or 0)
        if cursor.get("is_end"):
            if all_count and accessible < all_count:
                return CursorDecision(None, "visibility_gap")
            return CursorDecision(None, "source_exhausted")
        next_offset = str((cursor.get("pagination_reply") or {}).get("next_offset") or "")
        if not next_offset:
            return CursorDecision(None, "source_exhausted")
        if next_offset == str(state.get("o") or ""):
            return CursorDecision(None, "access_limited")
        return json.dumps({"o": next_offset, "n": accessible}, separators=(",", ":"))
