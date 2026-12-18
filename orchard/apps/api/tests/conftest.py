"""测试公共设施：内存 SQLite + 覆盖 get_session + 预置角色/账号。

- 用 httpx.ASGITransport 在 pytest-asyncio 的事件循环内直接发请求，
  与 aiosqlite 引擎同循环，避免 TestClient 跨线程跨循环问题；
- ASGITransport 不触发 lifespan（不连 PostgreSQL、不写日志文件），测试完全隔离；
- 每个测试独立建库（函数级 fixture），互不污染。
"""

from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  注册全部模型，保证 create_all 建全表
from app.core.http.idempotency import InMemoryIdempotencyStore
from app.core.http.rate_limit import InMemoryRateLimitStore
from app.core.permissions import MASTERDATA_READ
from app.core.session_store import InMemorySessionStore, get_session_store
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app.modules.auth import security
from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import hash_password
from app.modules.auth.stores import (
    InMemoryLoginThrottleStore,
    InMemoryUserCacheStore,
    get_login_throttle,
    get_user_cache,
)
from app.modules.decision.cooldown import InMemoryCooldownStore, get_cooldown_store

TEST_PASSWORD = "Passw0rd!2026"


@pytest.fixture
def admin_password() -> str:
    """预置管理员密码（会话类测试需要自行登录拿 cookie）。"""
    return TEST_PASSWORD


@pytest_asyncio.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """独立内存库：HTTP 客户端与测试预置数据共用同一个库（SQLite 内存单连接池）。"""
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[httpx.AsyncClient]:
    """独立内存库 + 预置角色/账号的测试客户端。"""
    logger.remove()  # 测试静默 loguru，避免访问日志刷屏
    # 低成本 Argon2 参数加速散列（仅测试进程内生效）
    security._hasher = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)

    async def override_session() -> AsyncIterator[AsyncSession]:
        """与 app.db.session.get_session 相同的 commit-on-success 语义。"""
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = override_session
    # 会话存储用内存实现，测试不依赖 Redis
    store = InMemorySessionStore()
    app.dependency_overrides[get_session_store] = lambda: store
    login_throttle = InMemoryLoginThrottleStore()
    user_cache = InMemoryUserCacheStore()
    cooldown_store = InMemoryCooldownStore()
    # 幂等存储同样用内存实现，测试不依赖 Redis
    app.state.idempotency_store = InMemoryIdempotencyStore()
    # 接口限流用内存计数，测试不依赖 Redis
    app.state.rate_limit_store = InMemoryRateLimitStore()
    # 登录限流与用户快照缓存同样用内存实现（固定实例，跨请求计数），测试不依赖 Redis
    app.dependency_overrides[get_login_throttle] = lambda: login_throttle
    app.dependency_overrides[get_user_cache] = lambda: user_cache
    # 平台冷却同样用内存实现，测试不依赖 Redis
    app.dependency_overrides[get_cooldown_store] = lambda: cooldown_store

    async with session_factory() as session:
        roles = {
            "super_admin": Role(
                code="super_admin", name="超级管理员", permissions=["*"], is_builtin=True
            ),
            "viewer": Role(code="viewer", name="只读", permissions=[MASTERDATA_READ]),
        }
        session.add_all(roles.values())
        await session.flush()
        session.add_all(
            [
                SysUser(
                    username="admin",
                    password_hash=hash_password(TEST_PASSWORD),
                    name="管理员",
                    role_id=roles["super_admin"].id,
                ),
                SysUser(
                    username="viewer",
                    password_hash=hash_password(TEST_PASSWORD),
                    name="只读用户",
                    role_id=roles["viewer"].id,
                ),
                SysUser(
                    username="disabled",
                    password_hash=hash_password(TEST_PASSWORD),
                    name="停用账号",
                    role_id=roles["super_admin"].id,
                    status=0,
                ),
            ]
        )
        await session.commit()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        yield http

    app.dependency_overrides.pop(get_session, None)


async def _login(client: httpx.AsyncClient, username: str) -> dict[str, str]:
    resp = await client.post(
        "/api/admin/auth/login", json={"username": username, "password": TEST_PASSWORD}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True, body
    return {"Authorization": f"Bearer {body['data']['access_token']}"}


@pytest_asyncio.fixture
async def admin_headers(client: httpx.AsyncClient) -> dict[str, str]:
    """超管登录态（权限 "*"）。"""
    return await _login(client, "admin")


@pytest_asyncio.fixture
async def viewer_headers(client: httpx.AsyncClient) -> dict[str, str]:
    """只读角色登录态（仅 masterdata:read）。"""
    return await _login(client, "viewer")