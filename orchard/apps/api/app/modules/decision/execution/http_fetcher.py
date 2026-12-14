"""HTTP 抓取：实现 pipeline.Fetcher 协议。

风控约定：401/403/429/503 视为被封禁 → `FetchBlocked`（上层据此冷却平台）；
其余 4xx/5xx、超时、超大响应 → `FetchError`（按普通失败重试）。

为什么把 503 也算封禁：惠农网实测在连续请求后会返回 503 + 869 字节拦截页，
与"服务端临时不可用"难以区分；宁可冷却一轮（medium 档 6h），也不要在风控期重试加码。
"""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from ..collectors import FetchTarget

BLOCKED_STATUS = {401, 403, 429, 503}
DEFAULT_UA = "Mozilla/5.0 (compatible; orchard-collector/0.1; +self-hosted)"


class FetchError(RuntimeError):
    """抓取失败（可重试）。"""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class FetchBlocked(FetchError):
    """被目标站拒绝/限流（应触发平台冷却，不要重试）。

    `retry_after` 是站点通过 `Retry-After` 头给出的等待秒数（若提供），
    冷却时长取它与风险档估算值的较大者；`body` 是被拒页面的文本片段，
    由上层落成失败快照（`file_asset`）便于复盘。
    """

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        retry_after: int | None = None,
        body: str | None = None,
    ) -> None:
        super().__init__(message, status=status)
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
                    target.method, target.url, headers=headers, content=content
                )
        except httpx.HTTPError as exc:
            raise FetchError(f"请求失败：{target.url}（{exc.__class__.__name__}）") from exc

        if response.status_code in BLOCKED_STATUS:
            retry_after = parse_retry_after(response.headers.get("retry-after"))
            raise FetchBlocked(
                f"目标站拒绝：{response.status_code}",
                status=response.status_code,
                retry_after=retry_after,
                body=response.text[:200_000],
            )
        if response.status_code >= 400:
            raise FetchError(
                f"目标站返回 {response.status_code}", status=response.status_code
            )
        if len(response.content) > self._max_bytes:
            raise FetchError(f"响应过大：{len(response.content)} bytes")
        content_type = response.headers.get("content-type", "")
        if content_type and "html" not in content_type and "json" not in content_type:
            raise FetchError(f"非文本响应：{content_type}")

        response.encoding = response.encoding or "utf-8"
        return response.text
