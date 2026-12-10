"""HTTP 抓取：实现 pipeline.Fetcher 协议。

风控约定：403/429/401 视为被封禁 → `FetchBlocked`（上层据此冷却平台）；
其余 4xx/5xx、超时、超大响应 → `FetchError`（按普通失败重试）。
"""

from __future__ import annotations

import httpx

from ..collectors import FetchTarget

BLOCKED_STATUS = {401, 403, 429}
DEFAULT_UA = "Mozilla/5.0 (compatible; orchard-collector/0.1; +self-hosted)"


class FetchError(RuntimeError):
    """抓取失败（可重试）。"""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class FetchBlocked(FetchError):
    """被目标站拒绝/限流（应触发平台冷却，不要重试）。"""


class HttpxFetcher:
    """轻量 HTTP 抓取：默认 15s 超时、2MB 上限、只接受文本响应。"""

    def __init__(
        self,
        *,
        timeout_seconds: float = 15.0,
        max_bytes: int = 2_000_000,
        user_agent: str = DEFAULT_UA,
        referer: str | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._max_bytes = max_bytes
        self._ua = user_agent
        self._referer = referer

    async def fetch(self, target: FetchTarget) -> str:
        headers = {"User-Agent": self._ua, **target.headers}
        if self._referer and "Referer" not in headers:
            headers["Referer"] = self._referer
        try:
            async with httpx.AsyncClient(timeout=self._timeout, follow_redirects=True) as client:
                response = await client.request(target.method, target.url, headers=headers)
        except httpx.HTTPError as exc:
            raise FetchError(f"请求失败：{target.url}（{exc.__class__.__name__}）") from exc

        if response.status_code in BLOCKED_STATUS:
            raise FetchBlocked(f"目标站拒绝：{response.status_code}", status=response.status_code)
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
