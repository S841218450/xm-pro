from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import settings


def create_engine(database_url: str) -> AsyncEngine:
    """创建异步引擎；连接池参数面向单机小并发行配置。"""
    return create_async_engine(
        database_url,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        echo=False,
    )


engine = create_engine(settings.database_url)


@asynccontextmanager
async def engine_lifespan() -> AsyncIterator[None]:
    """引擎生命周期：应用启动前已建池，退出时释放全部连接。

    用法：挂在 FastAPI lifespan 中，保证优雅停机时连接正常归还。
    """
    try:
        yield
    finally:
        await engine.dispose()
