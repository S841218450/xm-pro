"""气象预警采集器：单次抓全国全量 JSON（无翻页，白名单靠关键词过滤）。"""

from __future__ import annotations

from typing import Any

from ..base import FetchTarget
from .spec import SPEC


class WeatherAlarmCollector:
    spec = SPEC

    async def build_targets(
        self, *, keyword: str, page_cursor: int, params: dict[str, Any]
    ) -> list[FetchTarget]:
        if page_cursor > 1:
            return []
        url = str(params.get("alarm_url", SPEC.default_params["alarm_url"]))
        # 该接口按 Referer 判来源，缺了会返回空壳
        return [FetchTarget(url=url, headers={"Referer": "http://www.weather.com.cn/"})]

    def has_next(self, *, page_cursor: int, page_item_count: int, new_item_count: int) -> bool:
        return False
