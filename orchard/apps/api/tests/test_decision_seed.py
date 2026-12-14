"""初始采集计划 seed：覆盖全部启用采集器、参数可校验、可重复执行。"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.decision.collectors import list_collectors
from app.modules.decision.models import CollectPlan, CollectSubtask
from app.modules.decision.seed import SEED_PLANS, seed_plans

pytestmark = pytest.mark.asyncio


async def test_seed_creates_plans_once(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """首跑建齐计划与子任务，二跑不新增（幂等）。"""
    async with session_factory() as session:
        created = await seed_plans(session)
        await session.commit()
    assert created == [plan.name for plan in SEED_PLANS]

    async with session_factory() as session:
        assert await session.scalar(select(func.count(CollectPlan.id))) == len(SEED_PLANS)
        subtasks = list((await session.scalars(select(CollectSubtask))).all())

    # 全部启用采集器都有子任务；gx_gov 因 list 文件名差异拆在两个计划（共 11 个子任务）
    codes = [subtask.collector_code for subtask in subtasks]
    assert set(codes) == {spec.code for spec in list_collectors()}
    assert codes.count("gx_gov") == 2
    assert len(codes) == sum(len(plan.subtasks) for plan in SEED_PLANS)
    assert all(subtask.enabled for subtask in subtasks)
    # 列表型采集器不强制关键词，但气象白名单必须落库
    weather = next(sub for sub in subtasks if sub.collector_code == "weather_alarm")
    assert weather.keywords and len(weather.keywords) <= 10

    async with session_factory() as session:
        assert await seed_plans(session) == []
        await session.commit()
    async with session_factory() as session:
        assert await session.scalar(select(func.count(CollectSubtask.id))) == len(subtasks)
