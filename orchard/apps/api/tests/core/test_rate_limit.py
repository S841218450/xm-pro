"""接口限流测试：超阈值 429/1008，health 探针豁免（决策 2026-12-14 §2.3）。"""

import httpx
import pytest

from app.core.config import settings
from app.core.http.error_codes import RATE_LIMITED

pytestmark = pytest.mark.asyncio


async def test_rate_limit_returns_429(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "rate_limit_per_minute", 5)

    responses = [await client.get("/api/admin/auth/me") for _ in range(8)]

    statuses = [r.status_code for r in responses]
    assert statuses.count(429) >= 1
    limited = next(r for r in responses if r.status_code == 429)
    assert limited.json()["code"] == RATE_LIMITED


async def test_health_is_exempt(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "rate_limit_per_minute", 1)
    # 先耗尽配额
    await client.get("/api/admin/auth/me")
    await client.get("/api/admin/auth/me")

    health = await client.get("/api/health")

    assert health.status_code == 200
    assert health.json()["success"] is True
