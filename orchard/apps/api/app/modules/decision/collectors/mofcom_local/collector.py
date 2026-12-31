"""地方监测采集器：POST 表单翻页取列表 JSON，正文由两段式详情解析取价。"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from ..base import FetchTarget
from .spec import SPEC

LIST_URL = "https://cif.mofcom.gov.cn/cif/moreReport.fhtml"
REFERER = "https://cif.mofcom.gov.cn/cif/listIndex.fhtml?nodeid=10400_10402_10360"
FORM_HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Referer": REFERER,
    "X-Requested-With": "XMLHttpRequest",
}


class MofcomLocalCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        page = int(page_cursor)
        if page > int(params.get("max_pages", 2)):
            return []
        body = urlencode(
            {
                "nodeId": str(params.get("node_id", "10400_10402_10360")),
                "pageNo": page,
                "pageSize": int(params.get("page_size", 50)),
            }
        )
        return [FetchTarget(url=LIST_URL, method="POST", headers=dict(FORM_HEADERS), body=body)]

    def has_next(self, *, page_cursor: str, page_item_count: int, new_item_count: int) -> bool:
        return page_item_count > 0
