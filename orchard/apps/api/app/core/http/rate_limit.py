"""接口限流：固定窗口按 IP 计数（决策 2026-12-14 §2.3）。

- 键 `orchard:ratelimit:{分钟桶}:{ip}`，60 秒窗口默认 600 次（`rate_limit_per_minute`）；
- 豁免 `/api/health*`（运维探针不能被限流打挂）；
- 超限返回 429 + `RATE_LIMITED(1008)` 统一信封；
- IP 取 `X-Forwarded-For` 首段（1Panel nginx 反代注入），缺失回退 socket client；
- 存储 Protocol + Redis/内存双实现，测试覆盖为内存实现；
- 纯 ASGI 中间件（与幂等中间件同风格）。
"""

from __future__ import annotations

import json
import time
from typing import Any, Protocol

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.core.http.error_codes import RATE_LIMITED
from app.core.redis import get_redis

WINDOW_SECONDS = 60


def window_key(identifier: str, bucket: int) -> str:
    return f"{settings.rate_limit_key_prefix}{bucket}:{identifier}"


def client_ip(scope: Scope) -> str:
    """取客户端 IP：反代场景信任 X-Forwarded-For 首段，否则用直连地址。"""
    headers: list[tuple[bytes, bytes]] = scope.get("headers", [])
    for key, value in headers:
        if key.lower() == b"x-forwarded-for":
            first = value.decode(errors="replace").split(",")[0].strip()
            if first:
                return first
    client = scope.get("client")
    return str(client[0]) if client else "unknown"


class RateLimitStore(Protocol):
    """返回本次命中后窗口内计数。"""

    async def hit(self, key: str, window_seconds: int) -> int: ...


class RedisRateLimitStore:
    async def hit(self, key: str, window_seconds: int) -> int:
        client = get_redis()
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, window_seconds)
        return count


class InMemoryRateLimitStore:
    """测试实现：进程内字典计数（无过期清理，够单测用）。"""

    def __init__(self) -> None:
        self._data: dict[str, int] = {}

    async def hit(self, key: str, window_seconds: int) -> int:
        self._data[key] = self._data.get(key, 0) + 1
        return self._data[key]


def get_rate_limit_store() -> RateLimitStore:
    return RedisRateLimitStore()


class RateLimitMiddleware:
    """按 IP 固定窗口限流；限流总开关与阈值走 settings。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not settings.rate_limit_enabled:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path.startswith(f"{settings.api_prefix}/health"):
            await self.app(scope, receive, send)
            return

        store = _store(scope)
        bucket = int(time.time()) // WINDOW_SECONDS
        count = await store.hit(window_key(client_ip(scope), bucket), WINDOW_SECONDS)
        if count > settings.rate_limit_per_minute:
            await _send_error(send)
            return

        await self.app(scope, receive, send)


def _store(scope: Scope) -> RateLimitStore:
    app: Any = scope.get("app")
    store = getattr(getattr(app, "state", None), "rate_limit_store", None)
    return store if store is not None else get_rate_limit_store()


async def _send_error(send: Send) -> None:
    payload = _json_envelope(RATE_LIMITED, "请求过于频繁，请稍后再试")
    await send(
        {
            "type": "http.response.start",
            "status": 429,
            "headers": [(b"content-type", b"application/json"), (b"retry-after", b"60")],
        }
    )
    await send({"type": "http.response.body", "body": payload})


def _json_envelope(code: int, msg: str) -> bytes:
    return json.dumps(
        {"success": False, "code": code, "data": None, "msg": msg}, ensure_ascii=False
    ).encode()
