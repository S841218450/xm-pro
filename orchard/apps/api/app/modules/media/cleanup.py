"""媒体清理：过期的临时资产先删存储对象再删行，绑定资产不参与。"""

from __future__ import annotations

from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.storage import get_storage
from app.core.utils import utc_now

from . import repo


async def cleanup_expired_media(session: AsyncSession, *, limit: int | None = None) -> int:
    """清理一批过期临时媒体，返回删除行数；单条失败跳过留待下次。"""
    batch = limit or settings.media_cleanup_batch
    removed = 0
    while True:
        assets = await repo.list_expired_temp(session, now=utc_now(), limit=batch)
        if not assets:
            break
        failed = 0
        for asset in assets:
            try:
                await get_storage(asset.storage).delete(asset.object_key)
            except Exception as exc:  # 对象删不掉不阻塞整批，保留行待下次重试
                failed += 1
                logger.bind(component="media", stage="cleanup").warning(
                    "删除媒体对象失败：{} {}", asset.id, exc
                )
                continue
            await session.delete(asset)
            removed += 1
        await session.flush()
        if failed == len(assets):
            break
    return removed


def build_media_cleanup_tick(session_factory: async_sessionmaker[AsyncSession]) -> Any:
    """构造每日清理任务（随 worker 调度器注册）。"""

    async def tick() -> None:
        async with session_factory() as session:
            removed = await cleanup_expired_media(session)
            await session.commit()
            logger.bind(component="scheduler", stage="media_cleanup").info(
                "媒体临时文件清理完成：{} 条", removed
            )

    return tick
