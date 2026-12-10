"""会话测试（D2=B）：refresh cookie、续期轮换、旧 token 重放、登出吊销。"""

import httpx
import pytest

from app.core.config import settings

pytestmark = pytest.mark.asyncio

LOGIN = "/api/admin/auth/login"
REFRESH = "/api/admin/auth/refresh"
LOGOUT = "/api/admin/auth/logout"


async def _login(client: httpx.AsyncClient, password: str) -> httpx.Response:
    return await client.post(LOGIN, json={"username": "admin", "password": password})


async def test_login_sets_http_only_refresh_cookie(
    client: httpx.AsyncClient, admin_password: str
) -> None:
    response = await _login(client, admin_password)

    assert response.status_code == 200
    set_cookie = response.headers.get("set-cookie", "")
    assert settings.session_cookie_name in set_cookie
    assert "HttpOnly" in set_cookie
    assert f"Path={settings.session_cookie_path}" in set_cookie


async def test_refresh_rotates_and_returns_new_access_token(
    client: httpx.AsyncClient, admin_password: str
) -> None:
    await _login(client, admin_password)
    first_cookie = client.cookies.get(settings.session_cookie_name)

    refreshed = await client.post(REFRESH)

    assert refreshed.status_code == 200
    access = refreshed.json()["data"]["access_token"]
    assert refreshed.json()["data"]["expires_in"] > 0
    # 同秒签发的 JWT claims 相同，令牌内容可能一致；关键断言是「能用于 /me」+「refresh 已轮换」
    me = await client.get("/api/admin/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    second_cookie = client.cookies.get(settings.session_cookie_name)
    assert second_cookie and second_cookie != first_cookie


async def test_old_refresh_token_is_rejected_after_rotation(
    client: httpx.AsyncClient, admin_password: str
) -> None:
    await _login(client, admin_password)
    old_cookie = client.cookies.get(settings.session_cookie_name)
    await client.post(REFRESH)

    # 重放已被轮换掉的旧 token
    client.cookies.set(settings.session_cookie_name, old_cookie)
    replay = await client.post(REFRESH)

    assert replay.status_code == 401
    assert replay.json()["code"] == 1102


async def test_refresh_without_cookie_is_unauthorized(client: httpx.AsyncClient) -> None:
    client.cookies.clear()

    response = await client.post(REFRESH)

    assert response.status_code == 401
    assert response.json()["code"] == 1102


async def test_logout_revokes_refresh_token(
    client: httpx.AsyncClient, admin_password: str
) -> None:
    await _login(client, admin_password)
    cookie = client.cookies.get(settings.session_cookie_name)

    logged_out = await client.post(LOGOUT)

    assert logged_out.status_code == 200
    client.cookies.set(settings.session_cookie_name, cookie)
    after = await client.post(REFRESH)
    assert after.status_code == 401
