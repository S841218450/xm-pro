"""平台级冷却与空结果熔断（Redis TTL，可重建）。

三层语义：
1. **冷却**：被目标站拒绝（401/403/429/503）后一段时间内不再入队；
2. **升级**：24 小时内重复被拒，冷却按 1×/2×/4× 风险档递增，上限 48 小时；
3. **空结果熔断**：连续 N 轮「抓到了页面但 0 条」视为选择器失效/被反爬空壳，
   直接熔断 48 小时——否则会安静地每天抓空页面，形成无效死循环。
"""

from __future__ import annotations

from typing import Protocol

from app.core.redis import get_redis

KEY_PREFIX = "orchard:cooldown:"
STRIKE_PREFIX = "orchard:cooldown:strike:"
EMPTY_PREFIX = "orchard:cooldown:empty:"

STRIKE_WINDOW_SECONDS = 24 * 3600
EMPTY_STREAK_TTL_SECONDS = 7 * 24 * 3600
EMPTY_STREAK_THRESHOLD = 2
MAX_COOLDOWN_SECONDS = 48 * 3600
MIN_COOLDOWN_SECONDS = 60

Strike = int


class CooldownStore(Protocol):
    async def set(self, collector_code: str, seconds: int) -> None: ...

    async def active(self, collector_code: str) -> bool: ...

    async def ttl(self, collector_code: str) -> int: ...

    async def bump_strike(self, collector_code: str) -> int: ...

    async def bump_empty_streak(self, collector_code: str) -> int: ...

    async def reset_empty_streak(self, collector_code: str) -> None: ...


class RedisCooldownStore:
    async def set(self, collector_code: str, seconds: int) -> None:
        await get_redis().set(f"{KEY_PREFIX}{collector_code}", "1", ex=seconds)

    async def active(self, collector_code: str) -> bool:
        return bool(await get_redis().exists(f"{KEY_PREFIX}{collector_code}"))

    async def ttl(self, collector_code: str) -> int:
        ttl = await get_redis().ttl(f"{KEY_PREFIX}{collector_code}")
        return int(ttl) if ttl and ttl > 0 else 0

    async def bump_strike(self, collector_code: str) -> int:
        client = get_redis()
        key = f"{STRIKE_PREFIX}{collector_code}"
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, STRIKE_WINDOW_SECONDS)
        return count

    async def bump_empty_streak(self, collector_code: str) -> int:
        client = get_redis()
        key = f"{EMPTY_PREFIX}{collector_code}"
        count = int(await client.incr(key))
        if count == 1:
            await client.expire(key, EMPTY_STREAK_TTL_SECONDS)
        return count

    async def reset_empty_streak(self, collector_code: str) -> None:
        await get_redis().delete(f"{EMPTY_PREFIX}{collector_code}")


class InMemoryCooldownStore:
    """测试实现：与 Redis 版语义一致（计数、过期、重置）。"""

    def __init__(self, now: float = 0.0) -> None:
        self._until: dict[str, float] = {}
        self._strike: dict[str, tuple[int, float]] = {}
        self._empty: dict[str, tuple[int, float]] = {}
        self._now = now

    async def set(self, collector_code: str, seconds: int) -> None:
        self._until[collector_code] = self._now + seconds

    async def active(self, collector_code: str) -> bool:
        return self._until.get(collector_code, 0) > self._now

    async def ttl(self, collector_code: str) -> int:
        remaining = self._until.get(collector_code, 0) - self._now
        return int(remaining) if remaining > 0 else 0

    async def bump_strike(self, collector_code: str) -> int:
        count, expire_at = self._strike.get(collector_code, (0, 0))
        if expire_at <= self._now:
            count = 0
        count += 1
        self._strike[collector_code] = (count, self._now + STRIKE_WINDOW_SECONDS)
        return count

    async def bump_empty_streak(self, collector_code: str) -> int:
        count, expire_at = self._empty.get(collector_code, (0, 0))
        if expire_at <= self._now:
            count = 0
        count += 1
        self._empty[collector_code] = (count, self._now + EMPTY_STREAK_TTL_SECONDS)
        return count

    async def reset_empty_streak(self, collector_code: str) -> None:
        self._empty.pop(collector_code, None)


def plan_cooldown_seconds(
    *,
    tier_seconds: int,
    strike: Strike,
    retry_after: int | None = None,
) -> int:
    """冷却时长 = max(风险档 × 升级倍数, 站点 Retry-After)，夹在 [60s, 48h]。

    升级倍数：第 1 次 1×、第 2 次 2×、第 3 次及以后 4×。站点明确要求更久时以其为准。
    """
    multiplier = 1 if strike <= 1 else 2 if strike == 2 else 4
    seconds = max(tier_seconds * multiplier, retry_after or 0)
    return max(MIN_COOLDOWN_SECONDS, min(seconds, MAX_COOLDOWN_SECONDS))


def get_cooldown_store() -> CooldownStore:
    return RedisCooldownStore()


def cooldown_seconds_for(risk_level: str) -> int:
    """按风险档给出基础冷却（低 30min / 中 6h / 高 48h）。"""
    from .collectors.base import PACING, RiskLevel

    try:
        return PACING[RiskLevel(risk_level)].cooldown_minutes * 60
    except (KeyError, ValueError):
        return 30 * 60
