"""惠农网行情列表采集器：按页抓 SSR 列表，关键词只做入库前过滤。"""

from __future__ import annotations

import re
from typing import Any

from ..base import FetchTarget
from .spec import SPEC

_PAGE_SUFFIX = re.compile(r"-1/?$")


def page_url(base: str, page: int) -> list[str]:
    """把第 1 页 URL 转成第 N 页 URL；无法翻页时返回空（停止翻页）。"""
    if "{page}" in base:
        return [base.replace("{page}", str(page))]
    if _PAGE_SUFFIX.search(base):
        return [_PAGE_SUFFIX.sub(f"-{page}/", base)]
    return [base] if page == 1 else []


class HuiNongCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        targets: list[FetchTarget] = []
        for base in params.get("list_urls", []):
            targets.extend(FetchTarget(url=url) for url in page_url(str(base), page))
        return targets

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
