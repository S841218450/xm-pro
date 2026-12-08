import os
import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from loguru import logger
from sqlalchemy import text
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


def _masked_url() -> str:
    """日志用连接串：隐藏密码，避免敏感数据落日志。"""
    return engine.url.render_as_string(hide_password=True)


async def _check_db_connection() -> None:
    """启动探活：SELECT 1 验证连通性；失败输出两行原因后立即退出进程。

    用 os._exit 而非抛异常/SystemExit：uvicorn lifespan 会捕获任何异常并打印
    完整堆栈，只有硬退出能保证控制台只有两行干净的错误提示。
    """
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:
        # 取驱动原始异常（如 asyncpg），去掉 SQLAlchemy 包装的前缀与链接尾巴
        original = getattr(exc, "orig", None) or exc
        reason = str(original).strip() or original.__class__.__name__
        logger.error(f"数据库连接失败：{_masked_url()} —— {reason}")
        logger.error("请检查 .env 的 PG_* 配置（主机/端口/用户/密码/库名）与网络连通性，修正后重启")
        # 刷掉所有 sink 与标准流缓冲，避免硬退出吞掉日志
        logger.complete()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    logger.success(f"数据库连接成功：{_masked_url()}（pool_size=5, max_overflow=5）")


@asynccontextmanager
async def engine_lifespan() -> AsyncGenerator[None, None]:
    """引擎生命周期：启动时探活数据库，退出时释放全部连接。

    用法：挂在 FastAPI lifespan 中，保证优雅停机时连接正常归还。
    """
    try:
        await _check_db_connection()
        yield
    finally:
        await engine.dispose()
        logger.success("数据库连接池已释放（engine.dispose 完成）")
