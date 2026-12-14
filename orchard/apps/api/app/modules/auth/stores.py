"""auth 侧 Redis 存储实现：登录失败限流与用户快照缓存（决策 2026-12-14 §2.1/§2.2）。

统一约定：Protocol + Redis/内存双实现，依赖注入可替换，测试不依赖 Redis。
"""

from typing import Protocol

from app.core.config import settings
from app.core.redis import get_redis

from .schemas import AuthedUser

# ---- 登录失败限流：固定窗口计数防爆破 ----
FAILED_WINDOW_SECONDS = 15 * 60
FAILED_ATTEMPT_LIMIT = 5


def _login_fail_key(username: str) -> str:
    return f"{settings.login_throttle_key_prefix}{username}"


class LoginThrottleStore(Protocol):
    async def attempts(self, username: str) -> int: ...

    async def record_failure(self, username: str) -> None: ...

    async def clear(self, username: str) -> None: ...


class RedisLoginThrottleStore:
    """生产实现：INCR + 首次失败时设置窗口 TTL。

    密码错误与用户不存在都计数（同 1101，不引入枚举侧信道）；成功登录清零。
    """

    async def attempts(self, username: str) -> int:
        value = await get_redis().get(_login_fail_key(username))
        return int(value) if isinstance(value, str) else 0

    async def record_failure(self, username: str) -> None:
        client = get_redis()
        count = int(await client.incr(_login_fail_key(username)))
        if count == 1:
            await client.expire(_login_fail_key(username), FAILED_WINDOW_SECONDS)

    async def clear(self, username: str) -> None:
        await get_redis().delete(_login_fail_key(username))


class InMemoryLoginThrottleStore:
    """测试实现：进程内字典（无过期清理，语义与 Redis 版一致，够单测用）。"""

    def __init__(self) -> None:
        self._data: dict[str, int] = {}

    async def attempts(self, username: str) -> int:
        return self._data.get(username, 0)

    async def record_failure(self, username: str) -> None:
        self._data[username] = self._data.get(username, 0) + 1

    async def clear(self, username: str) -> None:
        self._data.pop(username, None)


def get_login_throttle() -> LoginThrottleStore:
    """依赖注入入口：生产用 Redis；测试覆盖为 InMemoryLoginThrottleStore。"""
    return RedisLoginThrottleStore()


# ---- 用户快照缓存：get_current_user 每请求免回源 PG ----

def user_cache_key(user_id: str) -> str:
    return f"{settings.user_cache_key_prefix}{user_id}"


class UserCacheStore(Protocol):
    async def get(self, user_id: str) -> AuthedUser | None: ...

    async def set(self, user: AuthedUser) -> None: ...

    async def invalidate(self, user_id: str) -> None: ...


class RedisUserCacheStore:
    """生产实现：AuthedUser JSON 存 Redis，TTL 与 access token 一致。

    禁用/改角色后旧快照最长残留 TTL（与 access token 无状态有效期一致）；
    未来新增用户管理接口必须在写路径调用 invalidate。
    """

    async def get(self, user_id: str) -> AuthedUser | None:
        raw = await get_redis().get(user_cache_key(user_id))
        if not isinstance(raw, str):
            return None
        return AuthedUser.model_validate_json(raw)

    async def set(self, user: AuthedUser) -> None:
        await get_redis().set(
            user_cache_key(user.id), user.model_dump_json(), ex=settings.user_cache_ttl_seconds
        )

    async def invalidate(self, user_id: str) -> None:
        await get_redis().delete(user_cache_key(user_id))


class InMemoryUserCacheStore:
    """测试实现：进程内字典（无过期清理，语义与 Redis 版一致，够单测用）。"""

    def __init__(self) -> None:
        self._data: dict[str, AuthedUser] = {}

    async def get(self, user_id: str) -> AuthedUser | None:
        return self._data.get(user_id)

    async def set(self, user: AuthedUser) -> None:
        self._data[user.id] = user

    async def invalidate(self, user_id: str) -> None:
        self._data.pop(user_id, None)


def get_user_cache() -> UserCacheStore:
    """依赖注入入口：生产用 Redis；测试覆盖为 InMemoryUserCacheStore。"""
    return RedisUserCacheStore()
