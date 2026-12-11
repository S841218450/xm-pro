"""run 内关键词进度（数量 ≤ 关键词上限，不分页）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectKeyword


async def list_keywords(session: AsyncSession, run_id: str) -> list[CollectKeyword]:
    stmt = (
        select(CollectKeyword)
        .where(CollectKeyword.run_id == run_id)
        # guard: allow-DB-008 单 run 关键词行 ≤50（关键词上限），全序扫描不建冗余索引
        .order_by(CollectKeyword.seq)
        .limit(50)
    )
    return list((await session.scalars(stmt)).all())
