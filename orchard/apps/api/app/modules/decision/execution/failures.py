"""采集失败分类：后端下发的封闭枚举，前端与处置逻辑只看枚举、不解析 message。

口径见《批次A骨架前置批》C3：风控类（rate_limited / blocked_login /
blocked_captcha）需要冷却或人工处理；provider_temporary / http_error 是可重试的
普通失败；empty 用于「抓到页但 0 条」的结果归因。
"""

from __future__ import annotations

from enum import StrEnum


class FailureKind(StrEnum):
    RATE_LIMITED = "rate_limited"
    BLOCKED_LOGIN = "blocked_login"
    BLOCKED_CAPTCHA = "blocked_captcha"
    PROVIDER_TEMPORARY = "provider_temporary"
    HTTP_ERROR = "http_error"
    EMPTY = "empty"


# 会触发平台级处置（冷却或人工 hold）的分类，其余算普通页级失败。
BLOCKING_KINDS = frozenset(
    {FailureKind.RATE_LIMITED, FailureKind.BLOCKED_LOGIN, FailureKind.BLOCKED_CAPTCHA}
)

# 403 响应里出现这些特征即按验证码拦截处理（不绕验证码，交人工/冷却）。
CAPTCHA_MARKERS = ("captcha", "验证码", "人机验证", "安全验证", "滑动验证", "geetest")

BLOCKED_STATUS = {401, 403, 429}


def classify_status(status: int, body: str | None = None) -> FailureKind:
    """HTTP 状态码 → 失败分类（403 结合响应体特征区分登录失效与验证码）。"""
    if status == 429:
        return FailureKind.RATE_LIMITED
    if status == 401:
        return FailureKind.BLOCKED_LOGIN
    if status == 403:
        lowered = (body or "").lower()
        if any(marker in lowered for marker in CAPTCHA_MARKERS):
            return FailureKind.BLOCKED_CAPTCHA
        return FailureKind.BLOCKED_LOGIN
    if status == 408 or status >= 500:
        return FailureKind.PROVIDER_TEMPORARY
    return FailureKind.HTTP_ERROR
