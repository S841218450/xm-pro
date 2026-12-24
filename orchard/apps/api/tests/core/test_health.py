"""探针测试：/api/health 只看进程，/api/health/ready 看依赖。"""

import httpx
import pytest

from app.main import app
from app.routers.health import redis_ready

pytestmark = pytest.mark.asyncio


async def test_health_is_dependency_free(client: httpx.AsyncClient) -> None:
    """存活探针不碰依赖，Redis/PG 挂掉也应 200。"""
    response = await client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["request_id"]


async def test_ready_degrades_when_redis_down(client: httpx.AsyncClient) -> None:
    """Redis 不可用：HTTP 503、success=false，且明确标出是哪个依赖失败。

    显式覆盖探针，不依赖「本机恰好没有 Redis」——否则开发机接了真 Redis 时用例会误报。
    """
    app.dependency_overrides[redis_ready] = lambda: False
    try:
        response = await client.get("/api/health/ready")

        assert response.status_code == 503
        body = response.json()
        assert body["success"] is False
        assert body["data"]["database"] is True
        assert body["data"]["redis"] is False
        assert body["data"]["status"] == "degraded"
    finally:
        app.dependency_overrides.pop(redis_ready, None)


async def test_ready_ok_when_dependencies_up(client: httpx.AsyncClient) -> None:
    """依赖都通：HTTP 200、success=true。"""
    app.dependency_overrides[redis_ready] = lambda: True
    try:
        response = await client.get("/api/health/ready")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"] == {"status": "ok", "database": True, "redis": True}
    finally:
        app.dependency_overrides.pop(redis_ready, None)
