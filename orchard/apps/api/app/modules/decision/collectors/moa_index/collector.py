"""200 指数采集器：单页 JSON（无翻页），一次抓取产出全部指标行。"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


class MoaIndexCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        if page > 1:
            return []  # 单页接口：第 2 页起无目标，触发 no_target 终止
        return [FetchTarget(url=str(params.get("url", SPEC.default_params["url"])))]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return False
