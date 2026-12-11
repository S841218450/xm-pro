"""采集数据保留：raw 原始行与失败快照文件按保留期清理（worker 每日执行）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast

from loguru import logger
from sqlalchemy import CursorResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.files import delete_files
from app.core.utils import utc_now
from app.modules.system.models import FileAsset

from .. import repo
from ..models import CollectRawItem

# 单批删除量：避免长事务锁表；循环直到取空
BATCH_SIZE = 2000


@dataclass(frozen=True)
class CleanupResult:
    """一次清理的留痕：删了多少行/文件、按多少天。"""

    keep_days: int
    raw_deleted: int
    assets_deleted: int
    files_deleted: int


async def cleanup_expired_data(
    session: AsyncSession, *, keep_days: int | None = None, now: datetime | None = None
) -> CleanupResult:
    """删除超过保留期的原始行与快照；先删文件再删行，失败只记日志。"""
    days = keep_days or settings.collect_raw_retention_days
    cutoff = (now or utc_now()) - timedelta(days=days)

    raw_deleted = 0
    while True:
        ids = list(
            (
                await session.scalars(
                    select(CollectRawItem.id)
                    .where(CollectRawItem.fetched_at < cutoff)
                    .limit(BATCH_SIZE)
                )
            ).all()
        )
        if not ids:
            break
        result = cast(
            CursorResult[Any],
            await session.execute(delete(CollectRawItem).where(CollectRawItem.id.in_(ids))),
        )
        raw_deleted += int(result.rowcount or 0)

    assets_deleted = 0
    files_deleted = 0
    while True:
        rows = await repo.list_assets_before(session, cutoff=cutoff, limit=BATCH_SIZE)
        if not rows:
            break
        paths = [row.path for row in rows]
        try:
            files_deleted += await delete_files(paths)
        except OSError as exc:  # 文件删不掉不阻塞行删除，留日志人工处理
            logger.bind(stage="cleanup").warning("删除资产文件失败：{}", exc)
        ids = [row.id for row in rows]
        result = cast(
            CursorResult[Any],
            await session.execute(delete(FileAsset).where(FileAsset.id.in_(ids))),
        )
        assets_deleted += int(result.rowcount or 0)

    await session.flush()
    return CleanupResult(
        keep_days=days,
        raw_deleted=raw_deleted,
        assets_deleted=assets_deleted,
        files_deleted=files_deleted,
    )


def build_retention_tick(session_factory: async_sessionmaker[AsyncSession]) -> Any:
    """构造每日清理任务（只在 worker 调度器里注册，不随 api 启动）。"""

    async def tick() -> None:
        async with session_factory() as session:
            result = await cleanup_expired_data(session)
            await session.commit()
            logger.bind(component="scheduler", stage="cleanup").info(
                "采集数据清理完成：raw={} 行，资产={} 条/{} 文件，保留 {} 天",
                result.raw_deleted,
                result.assets_deleted,
                result.files_deleted,
                result.keep_days,
            )

    return tick
