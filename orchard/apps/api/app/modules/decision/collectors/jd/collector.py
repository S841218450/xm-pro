"""京东商品详情采集器：首页铺垫 → goods_ids 商品页（浏览器通道，BROWSER_DETAIL）。"""

from __future__ import annotations

from typing import Any

from ...credentials import CookieStore
from ..base import FetchTarget
from .spec import SPEC

HOMEPAGE = "https://www.jd.com/"
ITEM_URL = "https://item.jd.com/{goods_id}.html"


class JdDetailCollector:
    spec = SPEC

    def __init__(self, cookie_store: CookieStore | None = None) -> None:
        self._store = cookie_store

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        """第 1 页一次给全：首页（铺 cookie 历史）+ 每个 goods_id 的详情页。"""
        if page_cursor != "1":
            return []
        store = self._store or CookieStore()
        cookies = store.cookie_header("jd_detail") or None
        goods_ids = [str(item).strip() for item in params.get("goods_ids", []) if str(item).strip()]
        targets = [FetchTarget(url=HOMEPAGE, cookies=cookies)]
        targets.extend(
            FetchTarget(url=ITEM_URL.format(goods_id=goods_id), cookies=cookies)
            for goods_id in goods_ids
        )
        return targets

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return False
