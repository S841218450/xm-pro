"""幂等键：写操作重复提交返回首次结果（接口规范 §6）。

实现要点：
- 只处理 POST/PUT/PATCH/DELETE 且带 `Idempotency-Key` 的请求；
- 键 = sha256(method + path + key)，值 = 首次响应的 status/content-type/body + 请求体哈希；
- 同一键 + 不同请求体 → 409 + `1007`（防止键复用产生错误结果）；
- 只缓存 JSON 响应且 status < 500（5xx 视为瞬时失败，不缓存）；
- **并发安全**（决策 2026-12-14 §2.4）：miss 后先 `SET NX` 占坑再执行；未占到坑的
  等待首次响应（最长 5s）后回放，超时则 409——同 key 并发不再各自执行一遍；
- 纯 ASGI 中间件（不缓冲流式响应语义），存储用 Redis，测试用内存实现。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from typing import Any, Protocol

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.http.error_codes import IDEMPOTENCY_KEY_CONFLICT
from app.core.redis import get_redis

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CACHE_HEADER = "Idempotent-Replayed"
LOCK_TTL_SECONDS = 30
WAIT_TIMEOUT_SECONDS = 5
WAIT_INTERVAL_SECONDS = 0.1


class IdempotencyStore(Protocol):
    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None: ...

    async def acquire_lock(self, key: str, ttl_seconds: int) -> bool: ...

    async def release_lock(self, key: str) -> None: ...


class RedisIdempotencyStore:
    """生产实现：JSON 串存 Redis，带 TTL；锁为 `SET NX EX`。"""

    async def get(self, key: str) -> dict[str, Any] | None:
        raw = await get_redis().get(key)
        if not isinstance(raw, str):
            return None
        loaded: dict[str, Any] = json.loads(raw)
        return loaded

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        await get_redis().set(key, json.dumps(value), ex=ttl_seconds)

    async def acquire_lock(self, key: str, ttl_seconds: int) -> bool:
        return bool(await get_redis().set(f"{key}:lock", "1", nx=True, ex=ttl_seconds))

    async def release_lock(self, key: str) -> None:
        await get_redis().delete(f"{key}:lock")


class InMemoryIdempotencyStore:
    """测试实现：进程内字典（不做过期清理，够单测用）；锁语义与 Redis 版一致。"""

    def __init__(self) -> None:
        self._data: dict[str, dict[str, Any]] = {}
        self._locks: dict[str, float] = {}

    async def get(self, key: str) -> dict[str, Any] | None:
        return self._data.get(key)

    async def save(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        self._data[key] = value

    async def acquire_lock(self, key: str, ttl_seconds: int) -> bool:
        expire_at = self._locks.get(f"{key}:lock", 0.0)
        if expire_at > time.monotonic():
            return False
        self._locks[f"{key}:lock"] = time.monotonic() + ttl_seconds
        return True

    async def release_lock(self, key: str) -> None:
        self._locks.pop(f"{key}:lock", None)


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
            await _replay_or_conflict(send, cached, body_hash)
            return

        if not await store.acquire_lock(cache_key, LOCK_TTL_SECONDS):
            # 同 key 并发：等待首次响应后回放，避免重复执行（决策 2026-12-14 §2.4）
            cached = await _wait_for_cached(store, cache_key, WAIT_TIMEOUT_SECONDS)
            if cached is None:
                await _send_error(send, 409, IDEMPOTENCY_KEY_CONFLICT, "相同幂等键请求正在处理")
            else:
                await _replay_or_conflict(send, cached, body_hash)
            return

        captured: dict[str, Any] = {"status": 0, "headers": [], "chunks": []}

        async def capture_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                captured["status"] = message["status"]
                captured["headers"] = message.get("headers", [])
            elif message["type"] == "http.response.body":
                captured["chunks"].append(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, _replay_receive(body), capture_send)
            # 先写缓存再放锁：否则等待方拿到锁后可能抢先执行第二次写。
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
        finally:
            await store.release_lock(cache_key)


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


async def _replay_or_conflict(send: Send, cached: dict[str, Any], body_hash: str) -> None:
    """回放缓存响应；请求体哈希不一致视为键复用，拒绝。"""
    if cached["request_hash"] != body_hash:
        await _send_error(send, 409, IDEMPOTENCY_KEY_CONFLICT, "幂等键已用于不同请求")
        return
    await _replay(send, cached)


async def _wait_for_cached(
    store: IdempotencyStore, cache_key: str, timeout_seconds: float
) -> dict[str, Any] | None:
    """轮询等首次响应落缓存；超时返回 None。"""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        cached = await store.get(cache_key)
        if cached is not None:
            return cached
        await asyncio.sleep(WAIT_INTERVAL_SECONDS)
    return None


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
