"""中国农业农村信息网采集器：TRS 风格翻页（第 1 页 `{base}/`，第 N 页 `index_{N-1}.htm`）。"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


def page_url(base: str, page: int) -> str:
    normalized = str(base).rstrip("/")
    if page == 1:
        return f"{normalized}/"
    return f"{normalized}/index_{page - 1}.htm"


class AgriInfoCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        base = str(params.get("list_url", SPEC.default_params["list_url"]))
        return [FetchTarget(url=page_url(base, page))]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
