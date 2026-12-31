"""HTTP 抓取状态映射：风控类走 FetchBlocked（冷却/人工 hold），其余走 FetchError（重试）。"""

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from app.modules.decision.collectors import FetchTarget
from app.modules.decision.execution.failures import FailureKind
from app.modules.decision.execution.http_fetcher import (
    FetchBlocked,
    FetchError,
    HttpxFetcher,
    parse_retry_after,
)

pytestmark = pytest.mark.asyncio


def _fetcher(handler) -> HttpxFetcher:
    return HttpxFetcher(transport=httpx.MockTransport(handler))


async def test_ok_returns_text() -> None:
    fetcher = _fetcher(lambda request: httpx.Response(200, html="<ul></ul>"))

    assert await fetcher.fetch(FetchTarget(url="http://x")) == "<ul></ul>"


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, FailureKind.BLOCKED_LOGIN),
        (403, FailureKind.BLOCKED_LOGIN),
        (429, FailureKind.RATE_LIMITED),
    ],
)
async def test_blocked_statuses(status: int, kind: FailureKind) -> None:
    fetcher = _fetcher(lambda request: httpx.Response(status, text="blocked"))

    with pytest.raises(FetchBlocked) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.status == status
    assert exc.value.failure_kind is kind
    assert exc.value.body == "blocked"  # 页面片段留给失败快照


async def test_captcha_body_is_blocked_captcha() -> None:
    fetcher = _fetcher(lambda request: httpx.Response(403, text="请完成安全验证后继续"))

    with pytest.raises(FetchBlocked) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.failure_kind is FailureKind.BLOCKED_CAPTCHA


@pytest.mark.parametrize("status", [500, 502, 503, 504])
async def test_5xx_is_provider_temporary(status: int) -> None:
    fetcher = _fetcher(lambda request: httpx.Response(status, text="boom"))

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert not isinstance(exc.value, FetchBlocked)
    assert exc.value.failure_kind is FailureKind.PROVIDER_TEMPORARY


async def test_other_4xx_is_http_error() -> None:
    fetcher = _fetcher(lambda request: httpx.Response(404, text="nope"))

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.failure_kind is FailureKind.HTTP_ERROR


async def test_network_error_is_retryable() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns fail", request=request)

    fetcher = _fetcher(boom)

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert not isinstance(exc.value, FetchBlocked)
    assert exc.value.failure_kind is FailureKind.PROVIDER_TEMPORARY


async def test_timeout_is_provider_temporary() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    fetcher = _fetcher(slow)

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.failure_kind is FailureKind.PROVIDER_TEMPORARY


def test_parse_retry_after_seconds() -> None:
    assert parse_retry_after("120") == 120
    assert parse_retry_after("0") is None
    assert parse_retry_after("abc") is None
    assert parse_retry_after(None) is None


def test_parse_retry_after_http_date() -> None:
    future = format_datetime(datetime.now(UTC) + timedelta(seconds=90), usegmt=True)

    seconds = parse_retry_after(future)

    assert seconds is not None and 60 <= seconds <= 90


async def test_blocked_carries_retry_after() -> None:
    fetcher = _fetcher(
        lambda request: httpx.Response(429, headers={"Retry-After": "300"}, text="slow down")
    )

    with pytest.raises(FetchBlocked) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.retry_after == 300
