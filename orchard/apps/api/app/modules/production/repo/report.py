"""任务上报数据访问：仅 SQL 组装，不含业务判断。"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import TaskReport


async def count_task_reports(session: AsyncSession, task_id: str) -> int:
    stmt = select(func.count(TaskReport.id)).where(TaskReport.task_id == task_id)
    return (await session.scalar(stmt)) or 0


async def list_reports(
    session: AsyncSession,
    *,
    task_id: str,
    limit: int,
    offset: int,
) -> tuple[list[TaskReport], int]:
    total = (
        await session.scalar(
            select(func.count(TaskReport.id)).where(TaskReport.task_id == task_id)
        )
    ) or 0
    stmt = (
        select(TaskReport)
        .where(TaskReport.task_id == task_id)
        .order_by(TaskReport.reported_at.desc(), TaskReport.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total
