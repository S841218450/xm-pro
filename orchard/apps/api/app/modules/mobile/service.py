"""今日页聚合编排：任务/进度、预警、价格卡四块（只读，不新增事实表）。

口径见 schemas 各块 docstring；数据范围（H5-0）由 scoped_farm_id 注入，
全局账号（farm_id 空）回全量。时间口径：家庭固定东八区（多时区后置），
「今日」按东八区日界切分，DB 存 UTC、出参 ISO 8601。
价格卡复用 decision 的按品种最新价聚合（产地参考价，近 30 天，取 2 个）。
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.schemas import AuthedUser, scoped_farm_id
from app.modules.decision import repo as decision_repo
from app.modules.decision.models import PRICE_CATEGORY_PRODUCE

from . import repo
from .schemas import (
    HomeAlertsBlock,
    HomePriceItem,
    HomePricesBlock,
    HomeTaskItem,
    HomeTasksBlock,
    MobileHomeOut,
)

HOME_TZ = ZoneInfo("Asia/Shanghai")
ITEMS_LIMIT = 20
SCOUTING_WINDOW = timedelta(days=7)
PRICE_WINDOW = timedelta(days=30)
PRICE_LIMIT = 2


def now_local() -> datetime:
    """东八区当前时间（模块级便于测试复用同一时点口径）。"""
    return datetime.now(HOME_TZ)


def today_bounds(now: datetime) -> tuple[datetime, datetime]:
    """今日起止（东八区日界，左闭右开）。"""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


async def get_home(session: AsyncSession, user: AuthedUser) -> MobileHomeOut:
    now = now_local()
    start, end = today_bounds(now)
    farm_id = scoped_farm_id(user)
    mine = user.employee_id

    total, done = await repo.count_today_tasks(session, farm_id=farm_id, start=start, end=end)
    overdue = await repo.count_overdue_tasks(session, farm_id=farm_id, now=now)
    open_tasks = await repo.list_open_tasks(
        session, farm_id=farm_id, until=end, limit=ITEMS_LIMIT, mine_assignee=mine
    )
    plot_names = await repo.get_plot_names(session, {task.plot_id for task in open_tasks})
    employee_names = await repo.get_employee_names(
        session, {task.assignee_id for task in open_tasks if task.assignee_id}
    )
    task_items = [
        HomeTaskItem(
            id=task.id,
            type=task.type,
            title=task.title,
            plot_name=plot_names.get(task.plot_id, task.plot_id),
            assignee_name=(
                employee_names.get(task.assignee_id, task.assignee_id)
                if task.assignee_id
                else None
            ),
            status=task.status,
            planned_at=task.planned_at,
            is_mine=bool(mine) and task.assignee_id == mine,
        )
        for task in open_tasks
    ]

    scouting_attention = await repo.count_attention_scoutings(
        session, farm_id=farm_id, since=now - SCOUTING_WINDOW
    )

    price_rows = await decision_repo.list_price_varieties(
        session,
        since=now - PRICE_WINDOW,
        limit=PRICE_LIMIT,
        category=PRICE_CATEGORY_PRODUCE,
    )
    price_items = [
        HomePriceItem(
            variety=variety,
            latest_price=latest_price,
            latest_at=latest_at,
            unit=unit,
            samples=samples,
            regions=regions[:2],
        )
        for variety, _, samples, latest_price, latest_at, unit, regions in price_rows
    ]

    return MobileHomeOut(
        date=now.date().isoformat(),
        tasks=HomeTasksBlock(total=total, done=done, overdue=overdue, items=task_items),
        alerts=HomeAlertsBlock(scouting_attention=scouting_attention),
        prices=HomePricesBlock(items=price_items),
    )
