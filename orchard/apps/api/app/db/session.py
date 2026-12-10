from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.engine import engine

session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：按请求提供数据库会话。

    事务约定（commit-on-success）：
    - 路由正常返回 → 自动 commit；
    - 抛出任何异常（含 BizError）→ 自动 rollback；
    - service 层内部多步写操作在同一会话内完成，无需自行 commit/rollback。
    """
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception as exc:
            await session.rollback()
            # 预期内异常（401/403/BizError）不打印 traceback；500 由全局 handler 记录
            logger.bind(error_type=type(exc).__name__).debug("事务回滚")
            raise


# 路由/依赖统一从这里取会话，禁止各模块各自声明 Annotated[AsyncSession, Depends(...)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
