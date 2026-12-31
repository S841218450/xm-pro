"""中国农科院要闻采集器：单页列表（约 5 条最新）。"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


class CaasNewsCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        if page > 1:
            return []
        return [FetchTarget(url=str(params.get("list_url", SPEC.default_params["list_url"])))]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return False
