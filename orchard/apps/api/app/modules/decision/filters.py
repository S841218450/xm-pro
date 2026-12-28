"""内置过滤规则（代码层）与用户规则（表）的匹配函数，统一产出 `filtered_by` 标签。

内置规则（噪音、短内容、时间异常）必过、先跑；用户配置规则（`collect_filter_rule`）
后跑、可关。标签格式 `rule_code@version`，用户规则版本取规则行 `version`。
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

RULES_VERSION = "1"

NOISE_WORDS = ("广告", "推广", "点击查看", "版权所有", "网站地图", "无障碍")
MIN_TITLE_CHARS = 8


@dataclass(frozen=True)
class FilterDecision:
    rule_code: str | None = None
    reason: str | None = None
    version: str = RULES_VERSION

    @property
    def filtered(self) -> bool:
        return self.rule_code is not None

    @property
    def tag(self) -> str | None:
        return f"{self.rule_code}@{self.version}" if self.rule_code else None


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


# 用户规则元组：(rule_code, words, version)
UserRule = tuple[str, tuple[str, ...], int]


def apply_user_rules(
    *, title: str, summary: str | None, rules: Iterable[UserRule]
) -> FilterDecision:
    """用户配置规则：keyword_exclude 命中即挡；keyword_include 一个都不命中即挡。"""
    text = f"{title} {summary or ''}"
    for rule_code, words, version in rules:
        if not words:
            continue
        if rule_code == "keyword_exclude":
            hit = next((word for word in words if word in text), None)
            if hit is not None:
                return FilterDecision("keyword_exclude", f"命中排除词「{hit}」", str(version))
        elif rule_code == "keyword_include" and not any(word in text for word in words):
            return FilterDecision("keyword_include", "未命中任一包含词", str(version))
    return FilterDecision()
