"""冷却策略测试：升级倍数、Retry-After 取较大值、上限夹取、计数语义。"""

import pytest

from app.modules.decision.cooldown import (
    EMPTY_STREAK_THRESHOLD,
    MAX_COOLDOWN_SECONDS,
    InMemoryCooldownStore,
    plan_cooldown_seconds,
)

pytestmark = pytest.mark.asyncio
TIER = 6 * 3600  # medium


def test_first_offense_uses_tier() -> None:
    assert plan_cooldown_seconds(tier_seconds=TIER, strike=1) == TIER


def test_escalates_on_repeat() -> None:
    # medium 档：6h → 12h → 24h（4× 倍数，尚未触顶）
    assert plan_cooldown_seconds(tier_seconds=TIER, strike=2) == TIER * 2
    assert plan_cooldown_seconds(tier_seconds=TIER, strike=3) == TIER * 4
    assert plan_cooldown_seconds(tier_seconds=TIER, strike=9) == TIER * 4
    # high 档 48h 起，4× 后被上限夹到 48h
    assert plan_cooldown_seconds(tier_seconds=48 * 3600, strike=3) == MAX_COOLDOWN_SECONDS


def test_retry_after_wins_when_longer() -> None:
    assert plan_cooldown_seconds(tier_seconds=1800, strike=1, retry_after=10_000) == 10_000


def test_retry_after_ignored_when_shorter() -> None:
    assert plan_cooldown_seconds(tier_seconds=TIER, strike=1, retry_after=60) == TIER


def test_floor_and_cap() -> None:
    assert plan_cooldown_seconds(tier_seconds=0, strike=1) == 60
    capped = plan_cooldown_seconds(tier_seconds=TIER, strike=4, retry_after=10**9)
    assert capped == MAX_COOLDOWN_SECONDS


async def test_strike_counts_within_window() -> None:
    store = InMemoryCooldownStore()

    assert await store.bump_strike("hui_nong") == 1
    assert await store.bump_strike("hui_nong") == 2
    assert await store.bump_strike("gx_gov") == 1  # 按平台独立


async def test_strike_window_expires() -> None:
    store = InMemoryCooldownStore()
    await store.bump_strike("hui_nong")
    store._now += 25 * 3600  # 越过 24h 窗口

    assert await store.bump_strike("hui_nong") == 1


async def test_empty_streak_bump_and_reset() -> None:
    store = InMemoryCooldownStore()

    assert await store.bump_empty_streak("hui_nong") == 1
    assert await store.bump_empty_streak("hui_nong") == EMPTY_STREAK_THRESHOLD
    await store.reset_empty_streak("hui_nong")
    assert await store.bump_empty_streak("hui_nong") == 1
