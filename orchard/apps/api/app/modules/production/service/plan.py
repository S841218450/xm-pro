"""生产计划业务：校验时间范围、推导 farm_id、编排 CRUD（flush 不 commit）。

数据范围（H5-0）：范围账号（farm_id 非空）的列表注入果园过滤，
详情/更新/删除校验资源归属，越权统一 1106；全局账号（farm_id 空）行为不变。
"""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    PROD_PLAN_HAS_TASKS,
    PROD_PLAN_NOT_FOUND,
    PROD_TIME_RANGE_INVALID,
    SCOPE_NOT_FOUND,
)
from app.core.http.exceptions import BizError
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import WorkPlan
from ..schemas import WorkPlanIn, WorkPlanQuery, WorkPlanUpdate
from ._common import require_plot

PLAN_UPDATE_NULLABLE = frozenset({"remark"})


def _validate_range(start_at: datetime, end_at: datetime) -> None:
    if end_at < start_at:
        raise BizError(PROD_TIME_RANGE_INVALID, "计划结束时间不能早于开始时间")


async def list_plans(
    session: AsyncSession, user: AuthedUser, q: WorkPlanQuery
) -> tuple[list[WorkPlan], int]:
    return await repo.list_plans(
        session,
        keyword=q.keyword,
        plot_id=q.plot_id,
        season=q.season,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )


async def create_plan(
    session: AsyncSession, user: AuthedUser, payload: WorkPlanIn
) -> WorkPlan:
    _validate_range(payload.start_at, payload.end_at)
    plot = await require_plot(session, payload.plot_id)
    ensure_farm_scope(user, plot.farm_id)
    data = payload.model_dump()
    data["farm_id"] = plot.farm_id
    plan = WorkPlan(**data)
    session.add(plan)
    await session.flush()
    return plan


async def get_plan(session: AsyncSession, user: AuthedUser, plan_id: str) -> WorkPlan:
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        if user.farm_id is None:
            raise BizError(PROD_PLAN_NOT_FOUND, f"生产计划不存在：{plan_id}")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "生产计划不存在或不属于当前果园")
    ensure_farm_scope(user, plan.farm_id)
    return plan


async def update_plan(
    session: AsyncSession, user: AuthedUser, plan_id: str, payload: WorkPlanUpdate
) -> WorkPlan:
    plan = await get_plan(session, user, plan_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=PLAN_UPDATE_NULLABLE)
    if data.get("plot_id"):
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)
        if plot.id != plan.plot_id and await repo.count_plan_tasks(session, plan.id) > 0:
            raise BizError(PROD_PLAN_HAS_TASKS, "计划下已有任务，不能更换地块")
        data["farm_id"] = plot.farm_id
    _validate_range(
        data.get("start_at", plan.start_at),
        data.get("end_at", plan.end_at),
    )
    for field, value in data.items():
        setattr(plan, field, value)
    await session.flush()
    return plan


async def delete_plan(session: AsyncSession, user: AuthedUser, plan_id: str) -> None:
    plan = await get_plan(session, user, plan_id)
    if await repo.count_plan_tasks(session, plan_id) > 0:
        raise BizError(PROD_PLAN_HAS_TASKS, "该生产计划下仍有任务，先删除或改挂任务")
    await session.delete(plan)
    await session.flush()
