"""HTTP 抓取：实现 pipeline.Fetcher 协议。

失败分类（C3）：401/403/429 属风控类 → `FetchBlocked`（上层据此冷却或人工 hold）；
5xx、超时、网络错属临时性失败 → `FetchError`（按普通失败重试）；其余 4xx、超大响应、
非文本响应 → `FetchError(http_error)`。分类结果一律挂在异常的 `failure_kind` 上，
上层与前端只看枚举，不解析 message。
"""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from ..collectors import FetchTarget
from .failures import BLOCKING_KINDS, FailureKind, classify_status

DEFAULT_UA = "Mozilla/5.0 (compatible; orchard-collector/0.1; +self-hosted)"


class FetchError(RuntimeError):
    """抓取失败（可重试）。"""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        failure_kind: FailureKind = FailureKind.HTTP_ERROR,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.failure_kind = failure_kind


class FetchBlocked(FetchError):
    """被目标站拒绝/限流：应触发平台冷却，不要重试。

    `retry_after` 为站点给出的等待秒数，冷却取它与风险档估算值的较大者；
    `body` 由上层落失败快照，便于复盘。
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        retry_after: int | None = None,
        body: str | None = None,
        failure_kind: FailureKind | None = None,
    ) -> None:
        kind = failure_kind or classify_status(status or 0, body)
        if kind not in BLOCKING_KINDS:
            kind = FailureKind.RATE_LIMITED
        super().__init__(message, status=status, failure_kind=kind)
        self.retry_after = retry_after
        self.body = body


def parse_retry_after(value: str | None) -> int | None:
    """解析 Retry-After：支持秒数与 HTTP 日期两种写法；无法解析返回 None。"""
    if not value:
        return None
    raw = value.strip()
    if raw.isdigit():
        seconds = int(raw)
        return seconds if seconds > 0 else None
    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    delta = (when - datetime.now(UTC)).total_seconds()
    return int(delta) if delta > 0 else None


class HttpxFetcher:
    """轻量 HTTP 抓取：默认 15s 超时、2MB 上限、只接受文本响应。"""

    def __init__(
        self,
        *,
        timeout_seconds: float = 15.0,
        max_bytes: int = 2_000_000,
        user_agent: str = DEFAULT_UA,
        referer: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._max_bytes = max_bytes
        self._ua = user_agent
        self._referer = referer
        self._transport = transport  # 测试注入 MockTransport

    async def fetch(self, target: FetchTarget) -> str:
        headers = {"User-Agent": self._ua, **target.headers}
        if self._referer and "Referer" not in headers:
            headers["Referer"] = self._referer
        content = target.body.encode("utf-8") if target.body is not None else None
        if content is not None and "Content-Type" not in headers:
            headers["Content-Type"] = "application/json"
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, follow_redirects=True, transport=self._transport
            ) as client:
                response = await client.request(
                    target.method,
                    target.url,
                    headers=headers,
                    content=content,
                    cookies=target.cookies,
                )
        except httpx.HTTPError as exc:
            raise FetchError(
                f"请求失败：{target.url}（{exc.__class__.__name__}）",
                failure_kind=FailureKind.PROVIDER_TEMPORARY,
            ) from exc

        if response.status_code >= 400:
            body = response.text[:200_000]
            kind = classify_status(response.status_code, body)
            if kind in BLOCKING_KINDS:
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                raise FetchBlocked(
                    f"目标站拒绝：{response.status_code}",
                    status=response.status_code,
                    retry_after=retry_after,
                    body=body,
                    failure_kind=kind,
                )
            raise FetchError(
                f"目标站返回 {response.status_code}",
                status=response.status_code,
                failure_kind=kind,
            )
        if len(response.content) > self._max_bytes:
            raise FetchError(
                f"响应过大：{len(response.content)} bytes",
                failure_kind=FailureKind.HTTP_ERROR,
            )
        content_type = response.headers.get("content-type", "")
        if content_type and "html" not in content_type and "json" not in content_type:
            raise FetchError(
                f"非文本响应：{content_type}", failure_kind=FailureKind.HTTP_ERROR
            )

        response.encoding = response.encoding or "utf-8"
        return response.text
