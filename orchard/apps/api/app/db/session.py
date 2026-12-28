from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.engine import engine

session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """按请求提供数据库会话：成功提交、异常回滚（commit-on-success）。

    已由 `CommitOnSuccessRoute` 提前提交/回滚时按 `session.info` 标记跳过；
    service 层不自行 commit/rollback。
    """
    async with session_factory() as session:
        request.state.db_session = session
        try:
            yield session
            if not session.info.get("committed") and not session.info.get("skip_commit"):
                await session.commit()
        except Exception as exc:
            await session.rollback()
            # 预期内异常（401/403/BizError）不打印 traceback；500 由全局 handler 记录
            logger.bind(error_type=type(exc).__name__).debug("事务回滚")
            raise


# 路由/依赖统一从这里取会话，禁止各模块各自声明 Annotated[AsyncSession, Depends(...)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
