"""平台级冷却：被封禁/熔断后一段时间内不再入队（Redis TTL，可重建）。

键：`orchard:cooldown:{collector_code}`；生产用 Redis，测试用内存实现。
"""

from __future__ import annotations

from typing import Protocol

from app.core.redis import get_redis

KEY_PREFIX = "orchard:cooldown:"


class CooldownStore(Protocol):
    async def set(self, collector_code: str, seconds: int) -> None: ...

    async def active(self, collector_code: str) -> bool: ...

    async def ttl(self, collector_code: str) -> int: ...


class RedisCooldownStore:
    async def set(self, collector_code: str, seconds: int) -> None:
        await get_redis().set(f"{KEY_PREFIX}{collector_code}", "1", ex=seconds)

    async def active(self, collector_code: str) -> bool:
        return bool(await get_redis().exists(f"{KEY_PREFIX}{collector_code}"))

    async def ttl(self, collector_code: str) -> int:
        ttl = await get_redis().ttl(f"{KEY_PREFIX}{collector_code}")
        return int(ttl) if ttl and ttl > 0 else 0


class InMemoryCooldownStore:
    """测试实现：只记过期时间戳。"""

    def __init__(self) -> None:
        self._until: dict[str, float] = {}
        self._now = 0.0

    async def set(self, collector_code: str, seconds: int) -> None:
        self._until[collector_code] = self._now + seconds

    async def active(self, collector_code: str) -> bool:
        return self._until.get(collector_code, 0) > self._now

    async def ttl(self, collector_code: str) -> int:
        remaining = self._until.get(collector_code, 0) - self._now
        return int(remaining) if remaining > 0 else 0


def get_cooldown_store() -> CooldownStore:
    return RedisCooldownStore()


def cooldown_seconds_for(risk_level: str) -> int:
    """按风险档决定冷却时长（低风险 30 分钟，中 6 小时，高 48 小时）。"""
    from .collectors.base import PACING, RiskLevel

    try:
        return PACING[RiskLevel(risk_level)].cooldown_minutes * 60
    except (KeyError, ValueError):
        return 30 * 60
