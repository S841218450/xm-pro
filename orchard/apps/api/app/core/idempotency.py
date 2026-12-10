"""幂等键：写操作重复提交返回首次结果（接口规范 §6）。

实现要点：
- 只处理 POST/PUT/PATCH/DELETE 且带 `Idempotency-Key` 的请求；
- 键 = sha256(method + path + key)，值 = 首次响应的 status/content-type/body + 请求体哈希；
- 同一键 + 不同请求体 → 409 + `1007`（防止键复用产生错误结果）；
- 只缓存 JSON 响应且 status < 500（5xx 视为瞬时失败，不缓存）；
- 纯 ASGI 中间件（不缓冲流式响应语义），存储用 Redis，测试用内存实现。
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Protocol

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.error_codes import IDEMPOTENCY_KEY_CONFLICT
from app.core.redis import get_redis

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CACHE_HEADER = "Idempotent-Replayed"


class IdempotencyStore(Protocol):
    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None: ...


class RedisIdempotencyStore:
    """生产实现：JSON 串存 Redis，带 TTL。"""

    async def get(self, key: str) -> dict[str, Any] | None:
        raw = await get_redis().get(key)
        if not isinstance(raw, str):
            return None
        loaded: dict[str, Any] = json.loads(raw)
        return loaded

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        await get_redis().set(key, json.dumps(value), ex=ttl_seconds)


class InMemoryIdempotencyStore:
    """测试实现：进程内字典（不做过期清理，够单测用）。"""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, Any]] = {}

    async def get(self, key: str) -> dict[str, Any] | None:
        return self._data.get(key)

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        self._data[key] = value


def get_idempotency_store() -> IdempotencyStore:
    return RedisIdempotencyStore()


def _digest(*parts: bytes) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(part)
        h.update(b"\x00")
    return h.hexdigest()


class IdempotencyMiddleware:
    """按 `Idempotency-Key` 头缓存首次响应，重复请求直接回放。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in MUTATING_METHODS:
            await self.app(scope, receive, send)
            return

        raw_key = _header(scope, "idempotency-key")
        if not raw_key:
            await self.app(scope, receive, send)
            return

        store = _store(scope)
        path = scope.get("path", "")
        cache_key = settings.idempotency_key_prefix + _digest(
            scope["method"].encode(), path.encode(), raw_key.encode()
        )

        body = await _read_body(receive)
        body_hash = _digest(body)

        cached = await store.get(cache_key)
        if cached is not None:
            if cached["request_hash"] != body_hash:
                await _send_error(send, 409, IDEMPOTENCY_KEY_CONFLICT, "幂等键已用于不同请求")
                return
            await _replay(send, cached)
            return

        captured: dict[str, Any] = {"status": 0, "headers": [], "chunks": []}

        async def capture_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                captured["status"] = message["status"]
                captured["headers"] = message.get("headers", [])
            elif message["type"] == "http.response.body":
                captured["chunks"].append(message.get("body", b""))
            await send(message)

        await self.app(scope, _replay_receive(body), capture_send)

        content_type = _header_of(captured["headers"], b"content-type").lower()
        if captured["status"] < 500 and content_type.startswith("application/json"):
            await store.save(
                cache_key,
                {
                    "status": captured["status"],
                    "headers": [
                        (k.decode(), v.decode(errors="replace"))
                        for k, v in captured["headers"]
                        if k.decode().lower() in {"content-type"}
                    ],
                    "body": b"".join(captured["chunks"]).decode(),
                    "request_hash": body_hash,
                },
                settings.idempotency_ttl_seconds,
            )


def _store(scope: Scope) -> IdempotencyStore:
    app = scope.get("app")
    store = getattr(getattr(app, "state", None), "idempotency_store", None)
    return store if store is not None else get_idempotency_store()


def _header(scope: Scope, name: str) -> str | None:
    target = name.lower().encode()
    for key, value in scope.get("headers", []):
        if key.lower() == target:
            decoded: str = value.decode(errors="replace")
            return decoded
    return None


def _header_of(headers: list[tuple[bytes, bytes]], name: bytes) -> str:
    for key, value in headers:
        if key.lower() == name:
            return value.decode(errors="replace")
    return ""


async def _read_body(receive: Receive) -> bytes:
    chunks: list[bytes] = []
    while True:
        message = await receive()
        chunks.append(message.get("body", b""))
        if not message.get("more_body", False):
            return b"".join(chunks)


def _replay_receive(body: bytes) -> Receive:
    """把已读出的请求体还给下游应用。"""

    sent = False

    async def receive() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    return receive


async def _replay(send: Send, cached: dict[str, Any]) -> None:
    headers = [(k.encode(), v.encode()) for k, v in cached["headers"]]
    headers.append((CACHE_HEADER.encode(), b"true"))
    await send({"type": "http.response.start", "status": cached["status"], "headers": headers})
    await send({"type": "http.response.body", "body": cached["body"].encode()})


async def _send_error(send: Send, status: int, code: int, msg: str) -> None:
    payload = json.dumps(
        {"success": False, "code": code, "data": None, "msg": msg}, ensure_ascii=False
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": payload})
