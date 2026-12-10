"""广西政务站群采集器实现：列表页按页翻，关键词只做入库前过滤。

TRS 列表页约定：第 1 页 `index.shtml`，第 N 页 `index_{N-1}.shtml`。
"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


class GovCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: int, params: dict[str, Any]
    ) -> list[FetchTarget]:
        suffix = "index.shtml" if page_cursor == 1 else f"index_{page_cursor - 1}.shtml"
        sites = [str(site).rstrip("/") for site in params.get("sites", [])]
        return [FetchTarget(url=f"{site}/{suffix}") for site in sites]

    def has_next(self, *, page_cursor: int, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
