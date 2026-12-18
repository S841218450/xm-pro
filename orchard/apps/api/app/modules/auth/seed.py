"""内置角色与账号 seed（幂等，可重复执行）。

用法：
    cd apps/api && uv run python -m app.modules.auth.seed

- 内置角色按架构 §2 定义；H5 会员（member）不在员工角色范围，不在此 seed；
- 超管初始账号固定在下方常量（不进配置/env，避免初始口令随环境漂移），
  仅首次创建；正式环境首次登录后必须改密码（改库或后续做管理接口）；
- 共机家人账号（H5-0）：绑主力手机一键授权的单账号，权限沿用 farm_manager，
  需先存在果园（PC 建园后重跑本 seed 即可），员工档案自动创建并双向关联；
- 密码散列用 Argon2id（security.hash_password）。
"""

import asyncio

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import (
    MASTERDATA_READ,
    MASTERDATA_WRITE,
    MEDIA_UPLOAD,
    PRODUCTION_READ,
    PRODUCTION_WRITE,
    SALES_READ,
    SALES_WRITE,
)
from app.db.session import session_factory
from app.modules.masterdata.models import Employee, Farm

from .models import Role, SysUser
from .security import hash_password

# 首次 seed 的超管账号：仅用于初始化，正式环境首次登录后必须改密码
ADMIN_INIT_USERNAME = "admin"
ADMIN_INIT_PASSWORD = "Admin@123456"

# 共机家人账号（V1 只建一个，绑主力手机；找回绑开发者手机号兜底）
FAMILY_USERNAME = "family"
FAMILY_PASSWORD = "Family@123456"
FAMILY_MEMBER_NAME = "家人"

# (code, name, permissions, remark)——权限码从 core.permissions 取，不硬拼字符串
BUILTIN_ROLES: list[tuple[str, str, list[str], str]] = [
    ("super_admin", "超级管理员", ["*"], "内置：全部权限"),
    (
        "farm_manager",
        "园长/生产负责人",
        [
            MASTERDATA_READ,
            MASTERDATA_WRITE,
            PRODUCTION_READ,
            PRODUCTION_WRITE,
            SALES_READ,
            SALES_WRITE,
            MEDIA_UPLOAD,
        ],
        "主数据/生产模块维护 + 销售台账 + 媒体上传（V1 家人记账沿用）",
    ),
    (
        "agronomist",
        "农技员",
        [MASTERDATA_READ, PRODUCTION_READ, PRODUCTION_WRITE],
        "主数据只读 + 生产记录",
    ),
    ("warehouse", "仓库管理员", [MASTERDATA_READ], "主数据只读；库存模块就绪后追加"),
    (
        "sales",
        "销售",
        [MASTERDATA_READ, SALES_READ, SALES_WRITE],
        "主数据只读 + 销售台账（V1 最小：记一笔/列表/已收未收）",
    ),
    ("finance", "财务", [MASTERDATA_READ], "主数据只读；报表模块就绪后追加"),
    ("worker", "工人", [], "只看自己的任务；任务权限随生产模块追加"),
]


async def seed_roles(session: AsyncSession) -> None:
    """按 code 幂等写入内置角色；已存在的不覆盖（允许管理员自行调整）。"""
    codes = [code for code, _name, _permissions, _remark in BUILTIN_ROLES]
    existing = set((await session.scalars(select(Role.code).where(Role.code.in_(codes)))).all())
    for code, name, permissions, remark in BUILTIN_ROLES:
        if code in existing:
            continue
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


async def seed_family_account(session: AsyncSession) -> None:
    """创建共机家人账号（仅首次；不存在才建）。

    依赖一个已存在的果园（V1 单果园）：无果园时跳过并提示，PC 建园后重跑即可；
    员工档案按名字幂等，作为家人名单选择器与账号的双向关联。
    """
    existing = await session.scalar(select(SysUser).where(SysUser.username == FAMILY_USERNAME))
    if existing is not None:
        return
    role = await session.scalar(select(Role).where(Role.code == "farm_manager"))
    if role is None:
        raise RuntimeError("缺少 farm_manager 角色，先执行 seed_roles")
    farm = (
        await session.scalars(select(Farm).where(Farm.deleted_at.is_(None)).limit(1))
    ).first()
    if farm is None:
        logger.warning("尚无果园，跳过家人账号 seed；PC 建园后重跑 python -m app.modules.auth.seed")
        return
    employee = (
        await session.scalars(
            select(Employee).where(
                Employee.name == FAMILY_MEMBER_NAME, Employee.deleted_at.is_(None)
            )
        )
    ).first()
    if employee is None:
        employee = Employee(name=FAMILY_MEMBER_NAME, role="家人", status="active")
        session.add(employee)
        await session.flush()
    session.add(
        SysUser(
            username=FAMILY_USERNAME,
            password_hash=hash_password(FAMILY_PASSWORD),
            name=FAMILY_MEMBER_NAME,
            phone=farm.contact,
            employee_id=employee.id,
            farm_id=farm.id,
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
        await seed_family_account(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
