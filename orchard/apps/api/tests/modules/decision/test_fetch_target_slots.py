"""C1 采集契约槽位：cookies 注入、UA 优先级、sign 钩子由共享 prepare_target 调用。"""

from dataclasses import replace

import httpx
import pytest

from app.modules.decision.collectors import FetchTarget
from app.modules.decision.execution.http_fetcher import HttpxFetcher
from app.modules.decision.execution.request import prepare_target

pytestmark = pytest.mark.asyncio


async def test_cookies_injected_and_target_ua_wins() -> None:
    seen: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["cookie"] = request.headers.get("cookie")
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, html="ok")

    fetcher = HttpxFetcher(transport=httpx.MockTransport(handler), user_agent="host-ua")
    target = FetchTarget(
        url="http://x",
        headers={"User-Agent": "collector-ua"},
        cookies={"SESSDATA": "s3cr3t"},
    )

    assert await fetcher.fetch(target) == "ok"
    assert "SESSDATA=s3cr3t" in (seen["cookie"] or "")
    assert seen["ua"] == "collector-ua"


async def test_default_ua_used_when_target_has_none() -> None:
    seen: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(200, html="ok")

    fetcher = HttpxFetcher(transport=httpx.MockTransport(handler), user_agent="host-ua")
    await fetcher.fetch(FetchTarget(url="http://x"))
    assert seen["ua"] == "host-ua"


async def test_prepare_target_calls_sign_with_fetcher_and_strips_hook() -> None:
    calls: list[tuple[str, object]] = []

    class _Fetcher:
        async def fetch(self, target: FetchTarget) -> str:
            return target.url

    fetcher = _Fetcher()

    async def signer(target: FetchTarget, got_fetcher: object) -> FetchTarget:
        calls.append((target.url, got_fetcher))
        return replace(target, url="http://signed", headers={"X-WBI": "1"})

    signed = await prepare_target(FetchTarget(url="http://raw", sign=signer), fetcher)

    assert calls == [("http://raw", fetcher)]
    assert signed.url == "http://signed"
    assert signed.headers == {"X-WBI": "1"}
    assert signed.sign is None  # 结果不再携带 sign，防递归/重复签名


async def test_prepare_target_without_sign_is_identity() -> None:
    class _Fetcher:
        async def fetch(self, target: FetchTarget) -> str:
            return target.url

    target = FetchTarget(url="http://raw")
    assert await prepare_target(target, _Fetcher()) is target
