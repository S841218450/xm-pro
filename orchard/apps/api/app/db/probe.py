"""数据库探活：探针逻辑留在 db 层，路由不直接持有 SQL。"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def ping_db(session: AsyncSession) -> bool:
    """SELECT 1 探活；失败不抛错（探针需要布尔判断）。"""
    try:
        await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
