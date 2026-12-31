"""广西政务站群采集器实现：列表页按页翻，关键词只做入库前过滤。

TRS 列表页约定：第 1 页 `index.shtml`，第 N 页 `index_{N-1}.shtml`。
站群内文件名不统一（青秀区是 `index.html`），由参数 `index_name` 指定首页文件名，
翻页按同一扩展名推导（`index_1.html`）。
"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


def list_file(index_name: str, page: int) -> str:
    """第 N 页文件名：首页原样，其余把 `index` 换成 `index_{N-1}`（保留扩展名）。"""
    if page == 1:
        return index_name
    stem, dot, ext = index_name.rpartition(".")
    if not dot:
        return f"{index_name}_{page - 1}"
    return f"{stem}_{page - 1}.{ext}"


class GovCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        index_name = str(params.get("index_name") or "index.shtml")
        suffix = list_file(index_name, page)
        sites = [str(site).rstrip("/") for site in params.get("sites", [])]
        return [FetchTarget(url=f"{site}/{suffix}") for site in sites]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
