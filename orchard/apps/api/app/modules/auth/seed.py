"""内置角色与超管账号 seed（幂等，可重复执行）。

用法：
    cd apps/api && uv run python -m app.modules.auth.seed

- 内置角色按架构 §2 定义；H5 会员（member）不在员工角色范围，不在此 seed；
- 超管初始账号固定在下方常量（不进配置/env，避免初始口令随环境漂移），
  仅首次创建；正式环境首次登录后必须改密码（改库或后续做管理接口）。
- 密码散列用 Argon2id（security.hash_password）。
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import MASTERDATA_READ, MASTERDATA_WRITE
from app.db.session import session_factory

from .models import Role, SysUser
from .security import hash_password

# 首次 seed 的超管账号：仅用于初始化，正式环境首次登录后必须改密码
ADMIN_INIT_USERNAME = "admin"
ADMIN_INIT_PASSWORD = "Admin@123456"

# (code, name, permissions, remark)——权限码从 core.permissions 取，不硬拼字符串
BUILTIN_ROLES: list[tuple[str, str, list[str], str]] = [
    ("super_admin", "超级管理员", ["*"], "内置：全部权限"),
    ("farm_manager", "园长/生产负责人", [MASTERDATA_READ, MASTERDATA_WRITE], "主数据维护"),
    ("agronomist", "农技员", [MASTERDATA_READ], "主数据只读"),
    ("warehouse", "仓库管理员", [MASTERDATA_READ], "主数据只读；库存模块就绪后追加"),
    ("sales", "销售", [MASTERDATA_READ], "主数据只读；销售模块就绪后追加"),
    ("finance", "财务", [MASTERDATA_READ], "主数据只读；报表模块就绪后追加"),
    ("worker", "工人", [], "只看自己的任务；任务权限随生产模块追加"),
]


async def seed_roles(session: AsyncSession) -> None:
    """按 code 幂等写入内置角色；已存在的不覆盖（允许管理员自行调整）。"""
    for code, name, permissions, remark in BUILTIN_ROLES:
        existing = await session.scalar(select(Role).where(Role.code == code))
        if existing is None:
            session.add(
                Role(code=code, name=name, permissions=permissions, is_builtin=True, remark=remark)
            )
    await session.flush()


async def seed_admin(session: AsyncSession) -> None:
    """创建初始超管账号（仅首次；不存在才建）。"""
    existing = await session.scalar(select(SysUser).where(SysUser.username == ADMIN_INIT_USERNAME))
    if existing is not None:
        return
    role = await session.scalar(select(Role).where(Role.code == "super_admin"))
    if role is None:
        raise RuntimeError("缺少 super_admin 角色，先执行 seed_roles")
    session.add(
        SysUser(
            username=ADMIN_INIT_USERNAME,
            password_hash=hash_password(ADMIN_INIT_PASSWORD),
            name="超级管理员",
            role_id=role.id,
            status=1,
        )
    )
    await session.flush()


async def seed() -> None:
    """幂等 seed 入口。"""
    async with session_factory() as session:
        await seed_roles(session)
        await seed_admin(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
