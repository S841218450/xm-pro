"""意图 → 参数草稿构建器（注册制，单一事实源）。

口径见《采集任务创建流程重构》决策 §3.3：
- 采集器可选注册 `param_builder(intent) -> ParamDraft`，后端纯函数实现；
- 前端把 Step1 产出的结构化意图换回参数草稿再微调；
- 无构建器的采集器只回通用关键词，参数沿用采集器默认值；
- 构建器同时是后续采集器 MCP（AI 建任务草稿）的复用件。

意图字段沿用前端 TargetConfig：products/origins/agriCategory/agriVarieties/
agriRegions/policyLevel/policyTopics/newsDirections/weatherDistricts/weatherTypes。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.core.http.error_codes import COLLECT_PARAM_INVALID
from app.core.http.exceptions import BizError

# 惠农网列表第 1 页 URL（站点全量行情），未贴入筛选 URL 时的默认值
HUI_NONG_DEFAULT_URL = "https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"
HUI_NONG_HOST = "cnhnb.com"
HUI_NONG_PATH_HINT = "/hangqing/cdlist-"
HUI_NONG_MANUAL_HINT = (
    "惠农网列表筛选编码未做模板化：请到 cnhnb.com 按品种/产地筛选后复制第 1 页地址，"
    "粘贴到「行情列表 URL」（域名 cnhnb.com，路径形如 /hangqing/cdlist-…）；不填则按全量列表抓取"
)
WEATHER_DEFAULT_URL = "http://product.weather.com.cn/alarm/grepalarm_cn.php"
WEATHER_NOTE = (
    "接口返回全国预警，关键词（区县白名单）只影响落库前过滤；预警类型（暴雨/高温等）不参与过滤"
)

# 意图里可直接作为关键词的字段（顺序即优先级）
KEYWORD_KEYS = (
    "products",
    "origins",
    "agriCategory",
    "agriVarieties",
    "agriRegions",
    "policyLevel",
    "policyTopics",
    "newsDirections",
    "weatherDistricts",
    "weatherTypes",
)


@dataclass(frozen=True)
class ParamDraft:
    """意图换出的参数草稿：params 为覆盖项（与默认参数合并），keywords 为建议关键词。"""

    params: dict[str, Any] = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)
    note: str | None = None
    manual_hint: str | None = None


def _dedupe(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in out:
            out.append(text)
    return out


def _str_list(intent: dict[str, Any], key: str) -> list[str]:
    raw = intent.get(key)
    if isinstance(raw, str):
        return [raw] if raw.strip() else []
    if not isinstance(raw, list):
        return []
    return _dedupe([str(item) for item in raw])


def default_keywords(intent: dict[str, Any]) -> list[str]:
    """无专属构建器时的通用关键词：意图各字段值按序合并去重。"""
    collected: list[str] = []
    for key in KEYWORD_KEYS:
        collected.extend(_str_list(intent, key))
    return _dedupe(collected)


def is_hui_nong_list_url(url: str) -> bool:
    """校验贴入的 URL 形态：cnhnb.com 域名 + cdlist 列表页路径。"""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    return host.endswith(HUI_NONG_HOST) and HUI_NONG_PATH_HINT in parsed.path


def build_hui_nong(intent: dict[str, Any]) -> ParamDraft:
    """惠农网：意图→关键词（品种/产地）；列表 URL 走强引导 + 形态校验（未模板化）。"""
    currency_keywords = _dedupe(_str_list(intent, "products") + _str_list(intent, "origins"))
    urls = _str_list(intent, "listUrls") + _str_list(intent, "list_urls")
    if not urls:
        return ParamDraft(
            params={"list_urls": [HUI_NONG_DEFAULT_URL]},
            keywords=currency_keywords,
            note="未贴入筛选 URL：按站点全量行情抓取，关键词只做落库过滤",
            manual_hint=HUI_NONG_MANUAL_HINT,
        )
    invalid = [url for url in urls if not is_hui_nong_list_url(url)]
    if invalid:
        raise BizError(
            COLLECT_PARAM_INVALID,
            f"行情列表 URL 需为 {HUI_NONG_HOST} 列表页（/hangqing/cdlist-…）：{invalid[0][:80]}",
        )
    return ParamDraft(
        params={"list_urls": urls},
        keywords=currency_keywords,
        note="已按贴入的列表 URL 生成参数；关键词只做落库前过滤",
    )


def build_weather_alarm(intent: dict[str, Any]) -> ParamDraft:
    """气象预警：区县→关键词白名单；接口地址固定全国接口。"""
    districts = _str_list(intent, "weatherDistricts")
    return ParamDraft(
        params={"alarm_url": WEATHER_DEFAULT_URL},
        keywords=districts,
        note=WEATHER_NOTE if districts else "未选区县：将不设关键词白名单，全国预警都会尝试入库",
    )


ParamBuilder = Callable[[dict[str, Any]], ParamDraft]

PARAM_BUILDERS: dict[str, ParamBuilder] = {
    "hui_nong": build_hui_nong,
    "weather_alarm": build_weather_alarm,
}


def get_param_builder(code: str) -> ParamBuilder | None:
    return PARAM_BUILDERS.get(code)
