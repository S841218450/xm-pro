"""Playwright 浏览器抓取：只由 browser-worker 使用，实现 pipeline.Fetcher 协议。

- target.url 导航、等页面可达（wait_until）后返回渲染后的 HTML；`FetchTarget.cookies`
  按目标域注入浏览器 context；不改 pipeline / parser 契约。
- Playwright 懒导入：未安装（未装 `browser` extra）时给可读的 FetchError。
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any
from urllib.parse import urlsplit

from ..collectors.base import FetchTarget
from .failures import FailureKind
from .http_fetcher import FetchError


class BrowserFetcher:
    """浏览器 Fetcher：一次 fetch 一个 context（cookie 槽位 → context cookies）。"""

    def __init__(
        self,
        *,
        timeout_ms: int = 30000,
        wait_until: str = "domcontentloaded",
        channel: str | None = None,
        headless: bool = True,
        opener: Callable[[], AbstractAsyncContextManager[Any]] | None = None,
    ) -> None:
        self._timeout_ms = timeout_ms
        self._wait_until = wait_until
        self._channel = channel
        self._headless = headless
        self._opener = opener or self._open_browser

    @asynccontextmanager
    async def _open_browser(self) -> AsyncIterator[Any]:
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise FetchError(
                "未安装 Playwright（uv sync --extra browser）", failure_kind=FailureKind.HTTP_ERROR
            ) from exc
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=self._headless, channel=self._channel)
            try:
                yield browser
            finally:
                await browser.close()

    async def fetch(self, target: FetchTarget) -> str:
        html = ""
        try:
            async with self._opener() as browser:
                context = await browser.new_context()
                try:
                    if target.cookies:
                        domain = urlsplit(target.url).hostname or ""
                        await context.add_cookies(
                            [
                                {"name": name, "value": value, "domain": domain, "path": "/"}
                                for name, value in target.cookies.items()
                            ]
                        )
                    page = await context.new_page()
                    await page.goto(
                        target.url, wait_until=self._wait_until, timeout=self._timeout_ms
                    )
                    html = await page.content()
                finally:
                    await context.close()
        except FetchError:
            raise
        except Exception as exc:  # noqa: BLE001 - 任意浏览器异常统一转 FetchError
            kind = (
                FailureKind.PROVIDER_TEMPORARY
                if "Timeout" in type(exc).__name__
                else FailureKind.HTTP_ERROR
            )
            raise FetchError(
                f"浏览器抓取失败：{target.url}（{type(exc).__name__}）", failure_kind=kind
            ) from exc
        if not html:
            raise FetchError(
                f"浏览器返回空页面：{target.url}", failure_kind=FailureKind.HTTP_ERROR
            )
        return str(html)
