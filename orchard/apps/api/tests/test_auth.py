"""auth 模块端到端测试：登录、当前用户、令牌与禁用账号。"""

import httpx
import pytest

from app.core.http.error_codes import (
    AUTH_FORBIDDEN,
    AUTH_INVALID_CREDENTIALS,
    AUTH_TOKEN_INVALID,
    AUTH_TOO_MANY_ATTEMPTS,
    AUTH_USER_DISABLED,
)

pytestmark = pytest.mark.asyncio

LOGIN_URL = "/api/admin/auth/login"
ME_URL = "/api/admin/auth/me"


async def test_login_success_returns_token_and_profile(
    client: httpx.AsyncClient,
) -> None:
    resp = await client.post(LOGIN_URL, json={"username": "admin", "password": "Passw0rd!2026"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0
    assert data["access_token"]
    user = data["user"]
    assert user["username"] == "admin"
    assert user["role_code"] == "super_admin"
    assert "*" in user["permissions"]


async def test_login_wrong_password(client: httpx.AsyncClient) -> None:
    resp = await client.post(LOGIN_URL, json={"username": "admin", "password": "wrong-pass"})

    body = resp.json()
    assert resp.status_code == 200
    assert body["success"] is False
    assert body["code"] == AUTH_INVALID_CREDENTIALS


async def test_login_unknown_user(client: httpx.AsyncClient) -> None:
    resp = await client.post(LOGIN_URL, json={"username": "ghost", "password": "whatever123"})

    body = resp.json()
    assert body["success"] is False
    assert body["code"] == AUTH_INVALID_CREDENTIALS  # 与密码错误同码，防枚举


async def test_login_disabled_user(client: httpx.AsyncClient) -> None:
    resp = await client.post(LOGIN_URL, json={"username": "disabled", "password": "Passw0rd!2026"})

    body = resp.json()
    assert body["success"] is False
    assert body["code"] == AUTH_USER_DISABLED


async def test_login_locked_after_repeated_failures(client: httpx.AsyncClient) -> None:
    """窗口内连续失败达阈值后锁定，正确密码也拒绝（决策 2026-12-14 §2.2）。"""
    for _ in range(5):
        await client.post(LOGIN_URL, json={"username": "admin", "password": "wrong-pass"})

    resp = await client.post(LOGIN_URL, json={"username": "admin", "password": "Passw0rd!2026"})

    assert resp.status_code == 429
    assert resp.json()["code"] == AUTH_TOO_MANY_ATTEMPTS


async def test_me_requires_token(client: httpx.AsyncClient) -> None:
    resp = await client.get(ME_URL)

    assert resp.status_code == 401
    body = resp.json()
    assert body["success"] is False
    assert body["code"] == AUTH_TOKEN_INVALID


async def test_me_rejects_invalid_token(client: httpx.AsyncClient) -> None:
    resp = await client.get(ME_URL, headers={"Authorization": "Bearer not-a-jwt"})

    assert resp.status_code == 401
    assert resp.json()["code"] == AUTH_TOKEN_INVALID


async def test_me_returns_current_user(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    resp = await client.get(ME_URL, headers=viewer_headers)

    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["username"] == "viewer"
    assert body["data"]["permissions"] == ["masterdata:read"]


async def test_logout_returns_envelope(client: httpx.AsyncClient) -> None:
    resp = await client.post("/api/admin/auth/logout")

    body = resp.json()
    assert body["success"] is True
    assert body["msg"] == "已登出"


async def test_forbidden_uses_1103(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    """只读角色写主数据 → 403 / 1103（权限校验在 masterdata 路由，此处验证契约）。"""
    resp = await client.post(
        "/api/admin/masterdata/farms", json={"name": "越权测试果园"}, headers=viewer_headers
    )

    assert resp.status_code == 403
    body = resp.json()
    assert body["success"] is False
    assert body["code"] == AUTH_FORBIDDEN