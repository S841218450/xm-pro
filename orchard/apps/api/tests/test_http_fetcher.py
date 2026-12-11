"""HTTP 抓取状态映射：封禁类走 FetchBlocked（冷却），其余走 FetchError（重试）。"""

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from app.modules.decision.collectors import FetchTarget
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


@pytest.mark.parametrize("status", [401, 403, 429, 503])
async def test_blocked_statuses(status: int) -> None:
    fetcher = _fetcher(lambda request: httpx.Response(status, text="blocked"))

    with pytest.raises(FetchBlocked) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert exc.value.status == status
    assert exc.value.body == "blocked"  # 页面片段留给失败快照


async def test_other_errors_are_retryable() -> None:
    fetcher = _fetcher(lambda request: httpx.Response(500, text="boom"))

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert not isinstance(exc.value, FetchBlocked)


async def test_network_error_is_retryable() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns fail", request=request)

    fetcher = _fetcher(boom)

    with pytest.raises(FetchError) as exc:
        await fetcher.fetch(FetchTarget(url="http://x"))
    assert not isinstance(exc.value, FetchBlocked)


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
