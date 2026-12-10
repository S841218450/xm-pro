"""会话存储：refresh token 的签发/轮换/吊销（D2=B：refresh 轮换 + Redis 会话）。

设计要点：
- access token 无状态（短 TTL），refresh token 有状态（可吊销）；
- 存 Redis 的只有 refresh 会话：键为 token 的 sha256（不落原文），值为 user_id + TTL；
- 轮换即「吊销旧 + 发新」，旧 refresh token 立即失效（重放即 401）；
- 测试用内存实现，避免引入 fakeredis 之类的新依赖。
"""

from __future__ import annotations

import hashlib
import secrets
import time
from typing import Protocol

from app.core.config import settings
from app.core.redis import get_redis

_SESSIONS: dict[str, tuple[str, float]] = {}


def new_refresh_token() -> str:
    """生成不可预测的 refresh token（原文只出现在 Cookie 里）。"""
    return secrets.token_urlsafe(32)


def token_key(token: str) -> str:
    """Redis 键：对 token 做 sha256，避免明文落库/落日志。"""
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return f"{settings.session_key_prefix}{digest}"


class SessionStore(Protocol):
    """会话存储协议：save/get/revoke。"""

    async def save(self, token: str, user_id: str, ttl_seconds: int) -> None: ...

    async def get(self, token: str) -> str | None: ...

    async def revoke(self, token: str) -> None: ...


class RedisSessionStore:
    """生产实现：Redis 带 TTL 的键。"""

    async def save(self, token: str, user_id: str, ttl_seconds: int) -> None:
        await get_redis().set(token_key(token), user_id, ex=ttl_seconds)

    async def get(self, token: str) -> str | None:
        value = await get_redis().get(token_key(token))
        return value if isinstance(value, str) else None

    async def revoke(self, token: str) -> None:
        await get_redis().delete(token_key(token))


class InMemorySessionStore:
    """测试实现：进程内字典 + 过期时间，语义与 Redis 版一致。"""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}

    async def save(self, token: str, user_id: str, ttl_seconds: int) -> None:
        _SESSIONS[token_key(token)] = (user_id, time.monotonic() + ttl_seconds)

    async def get(self, token: str) -> str | None:
        item = _SESSIONS.get(token_key(token))
        if item is None:
            return None
        user_id, expire_at = item
        if expire_at <= time.monotonic():
            _SESSIONS.pop(token_key(token), None)
            return None
        return user_id

    async def revoke(self, token: str) -> None:
        _SESSIONS.pop(token_key(token), None)


def get_session_store() -> SessionStore:
    """依赖注入入口：生产用 Redis；测试覆盖为 InMemorySessionStore。"""
    return RedisSessionStore()


async def rotate(store: SessionStore, old_token: str, user_id: str) -> str:
    """轮换：吊销旧 refresh token 并签发新 token，返回新 token。"""
    await store.revoke(old_token)
    new_token = new_refresh_token()
    await store.save(new_token, user_id, settings.refresh_token_expire_days * 86400)
    return new_token
