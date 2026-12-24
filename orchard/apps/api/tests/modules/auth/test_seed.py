"""seed 幂等性测试：内置角色与超管账号只建一次，密码可验证。"""

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.db.models  # noqa: F401  注册全部模型
from app.db.base import Base
from app.modules.auth import security
from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import verify_password
from app.modules.auth.seed import (
    ADMIN_INIT_PASSWORD,
    ADMIN_INIT_USERNAME,
    BUILTIN_ROLES,
    seed_admin,
    seed_roles,
)

pytestmark = pytest.mark.asyncio


async def test_seed_is_idempotent() -> None:
    security._hasher = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1)
    engine = create_async_engine("sqlite+aiosqlite://")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        # 连续执行两次，模拟重复部署
        for _ in range(2):
            async with factory() as session:
                await seed_roles(session)
                await seed_admin(session)
                await session.commit()

        async with factory() as session:
            roles = (await session.scalars(select(Role))).all()
            assert len(roles) == len(BUILTIN_ROLES)
            assert {role.code for role in roles} == {code for code, *_ in BUILTIN_ROLES}

            users = (await session.scalars(select(SysUser))).all()
            assert len(users) == 1
            admin = users[0]
            assert admin.username == ADMIN_INIT_USERNAME
            assert verify_password(ADMIN_INIT_PASSWORD, admin.password_hash)
    finally:
        await engine.dispose()