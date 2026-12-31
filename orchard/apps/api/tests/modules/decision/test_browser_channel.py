"""批次 B1：浏览器通道最小件——BrowserFetcher 契约与 collect_browser 路由。"""

from typing import Any

import pytest

from app.modules.decision.collectors import FetchTarget
from app.modules.decision.constants import (
    BROWSER_COLLECT_TYPE,
    COLLECT_TYPE,
    collect_job_type,
)
from app.modules.decision.execution.browser_fetcher import BrowserFetcher
from app.modules.decision.execution.failures import FailureKind
from app.modules.decision.execution.http_fetcher import FetchError

pytestmark = pytest.mark.asyncio


class _FakePage:
    def __init__(self, browser: "_FakeBrowser") -> None:
        self._browser = browser

    async def goto(self, url: str, *, wait_until: str, timeout: int) -> None:
        self._browser.goto = {"url": url, "wait_until": wait_until, "timeout": timeout}
        if self._browser.goto_error is not None:
            raise self._browser.goto_error

    async def content(self) -> str:
        return self._browser.html


class _FakeContext:
    def __init__(self, browser: "_FakeBrowser") -> None:
        self._browser = browser
        self.closed = False

    async def add_cookies(self, cookies: list[dict[str, Any]]) -> None:
        self._browser.cookies = cookies

    async def new_page(self) -> _FakePage:
        return _FakePage(self._browser)

    async def close(self) -> None:
        self.closed = True


class _FakeBrowser:
    html = "<html>ok</html>"

    def __init__(self) -> None:
        self.cookies: list[dict[str, Any]] = []
        self.goto: dict[str, Any] | None = None
        self.goto_error: BaseException | None = None
        self.context: _FakeContext | None = None

    async def new_context(self) -> _FakeContext:
        self.context = _FakeContext(self)
        return self.context


class _FakeCM:
    def __init__(self, browser: _FakeBrowser) -> None:
        self.browser = browser

    async def __aenter__(self) -> _FakeBrowser:
        return self.browser

    async def __aexit__(self, *exc: object) -> bool:
        return False


async def test_browser_fetcher_navigates_returns_html_and_injects_cookies() -> None:
    browser = _FakeBrowser()
    fetcher = BrowserFetcher(timeout_ms=1234, opener=lambda: _FakeCM(browser))

    html = await fetcher.fetch(
        FetchTarget(url="https://item.jd.com/123.html", cookies={"pt_key": "x"})
    )

    assert html == "<html>ok</html>"
    assert browser.goto == {
        "url": "https://item.jd.com/123.html",
        "wait_until": "domcontentloaded",
        "timeout": 1234,
    }
    assert browser.cookies == [
        {"name": "pt_key", "value": "x", "domain": "item.jd.com", "path": "/"}
    ]
    assert browser.context is not None and browser.context.closed is True


async def test_browser_fetcher_maps_timeout_to_provider_temporary() -> None:
    browser = _FakeBrowser()
    browser.goto_error = TimeoutError("nav timeout")
    fetcher = BrowserFetcher(opener=lambda: _FakeCM(browser))

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="https://www.jd.com/"))

    assert exc.value.failure_kind is FailureKind.PROVIDER_TEMPORARY


async def test_browser_fetcher_empty_html_is_error() -> None:
    browser = _FakeBrowser()
    browser.html = ""
    fetcher = BrowserFetcher(opener=lambda: _FakeCM(browser))

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="https://www.jd.com/"))

    assert exc.value.failure_kind is FailureKind.HTTP_ERROR


def test_collect_job_type_routes_browser_detail() -> None:
    assert collect_job_type("browser_detail") == BROWSER_COLLECT_TYPE
    assert collect_job_type("http_list") == COLLECT_TYPE
    assert collect_job_type("http_search") == COLLECT_TYPE
