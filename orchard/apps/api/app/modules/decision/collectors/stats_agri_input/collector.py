"""统计局旬报采集器：翻发布列表页，旬报正文由两段式详情解析取价。

分页约定（2026-12 实测）：第 1 页 `{base}/`，第 N 页 `{base}/index_{N-1}.html`。
"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


def page_url(base: str, page: int) -> list[str]:
    """第 N 页 URL；base 末尾斜杠可省。"""
    normalized = str(base).rstrip("/")
    if page == 1:
        return [f"{normalized}/"]
    return [f"{normalized}/index_{page - 1}.html"]


class StatsAgriCollector:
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
