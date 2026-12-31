"""B 站视频搜索采集器：build_targets 出 wbi/search 接口，sign 钩子每次补 wts/w_rid。"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from ..base import FetchTarget
from .spec import SPEC
from .wbi import WbiKeyStore

SEARCH_URL = "https://api.bilibili.com/x/web-interface/wbi/search/type"
SEARCH_REFERER = "https://search.bilibili.com/"
# 浏览器 UA 与 Referer 自洽：搜索接口对默认 UA/无 Referer 会出风控页
BILIBILI_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
BASE_HEADERS = {
    "User-Agent": BILIBILI_UA,
    "Referer": SEARCH_REFERER,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


class BilibiliSearchCollector:
    spec = SPEC

    def __init__(self) -> None:
        self._keys = WbiKeyStore()

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        query = {
            "search_type": "video",
            "keyword": keyword,
            "page": int(page_cursor),
            "page_size": 20,
        }
        url = f"{SEARCH_URL}?{urlencode(query)}"
        return [FetchTarget(url=url, headers=dict(BASE_HEADERS), sign=self._keys.sign)]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
