"""内置过滤规则（代码层，带 rule_code@version）。

用户配置规则（`collect_filter_rule`）走参数化匹配；本文件只放"必过"的
廉价规则：噪音、短内容、时间异常。命中即 `filtered_by = rule_code@version`。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

RULES_VERSION = "1"

NOISE_WORDS = ("广告", "推广", "点击查看", "版权所有", "网站地图", "无障碍")
MIN_TITLE_CHARS = 8


@dataclass(frozen=True)
class FilterDecision:
    rule_code: str | None = None
    reason: str | None = None

    @property
    def filtered(self) -> bool:
        return self.rule_code is not None

    @property
    def tag(self) -> str | None:
        return f"{self.rule_code}@{RULES_VERSION}" if self.rule_code else None


def apply_builtin_filters(
    *,
    title: str,
    summary: str | None,
    published_at: datetime | None,
    now: datetime,
    extra_noise_words: tuple[str, ...] = (),
) -> FilterDecision:
    """按「噪音 → 短内容 → 时间异常」顺序短路。"""
    text = title.strip()
    words = NOISE_WORDS + extra_noise_words
    if any(word in text for word in words):
        return FilterDecision("noise", "标题含噪音词")
    if len(text) < MIN_TITLE_CHARS:
        return FilterDecision("short_content", "标题过短")
    if not summary and not text:
        return FilterDecision("short_content", "无可用内容")
    if published_at is not None and published_at > now + timedelta(hours=1):
        return FilterDecision("future_time", "发布时间在未来")
    return FilterDecision()
