"""B0 骨架验收：health 接口信封豁免口径 + BizError 信封。"""

import pytest
from app.core.exceptions import BizError
from app.main import create_app
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def app():
    return create_app()


async def test_health_direct(app):
    """/api/health 豁免信封：直判 JSON，无 success/code 包裹。"""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_health_ready(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/health/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_biz_error_envelope(app):
    """业务错误：HTTP 200 + 信封 success=false。"""
    test_app = create_app()

    from fastapi import Request

    @test_app.get("/boom")
    async def boom(_: Request) -> object:  # noqa: ARG001
        raise BizError(1001, "测试业务错误")

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://t") as c:
        r = await c.get("/boom")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is False
    assert body["code"] == 1001
    assert body["msg"] == "测试业务错误"
