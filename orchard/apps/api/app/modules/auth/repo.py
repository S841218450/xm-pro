"""auth 模块数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.utils import utc_now

from .models import Role, SysUser


async def get_user_by_username(session: AsyncSession, username: str) -> SysUser | None:
    return (
        await session.scalars(
            select(SysUser).options(selectinload(SysUser.role)).where(SysUser.username == username)
        )
    ).first()


async def get_user_by_id(session: AsyncSession, user_id: str) -> SysUser | None:
    return (
        await session.scalars(
            select(SysUser).options(selectinload(SysUser.role)).where(SysUser.id == user_id)
        )
    ).first()


async def get_role_by_code(session: AsyncSession, code: str) -> Role | None:
    return (await session.scalars(select(Role).where(Role.code == code))).first()


async def touch_last_login(session: AsyncSession, user_id: str) -> None:
    await session.execute(
        update(SysUser).where(SysUser.id == user_id).values(last_login_at=utc_now())
    )


async def count_users(session: AsyncSession) -> int:
    return (await session.scalar(select(func.count(SysUser.id)))) or 0
