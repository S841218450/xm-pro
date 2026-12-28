"""农事排产业务：推导 farm_id、校验计划/负责人、编排 CRUD（flush 不 commit）。

数据范围（H5-0）：范围账号（farm_id 非空）的列表注入果园过滤，
详情/更新/删除校验资源归属，越权统一 1106；全局账号（farm_id 空）行为不变。
并发与一致性：更新/上报先锁任务行；状态统一经 `_task_rules.apply_task_status`。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    PROD_REF_NOT_FOUND,
    PROD_STATUS_TRANSITION_INVALID,
    PROD_TASK_HAS_RECORDS,
    PROD_TASK_NOT_FOUND,
    SCOPE_NOT_FOUND,
    VALIDATION_ERROR,
)
from app.core.http.exceptions import BizError
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import WorkPlan, WorkTask
from ..schemas import WorkTaskIn, WorkTaskQuery, WorkTaskUpdate
from ._common import require_employee, require_plan, require_plot
from ._task_rules import apply_task_status, ensure_assignee_for_status

TASK_UPDATE_NULLABLE = frozenset({"plan_id", "assignee_id", "remark"})


def _ensure_plan_matches_plot(
    plan: WorkPlan, *, plot_id: str, farm_id: str
) -> None:
    if plan.farm_id != farm_id or plan.plot_id != plot_id:
        raise BizError(PROD_REF_NOT_FOUND, "生产计划不属于当前果园/地块")


async def list_tasks(
    session: AsyncSession, user: AuthedUser, q: WorkTaskQuery
) -> tuple[list[WorkTask], int]:
    return await repo.list_tasks(
        session,
        keyword=q.keyword,
        status=q.status,
        task_type=q.type,
        plot_id=q.plot_id,
        plan_id=q.plan_id,
        assignee_id=q.assignee_id,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )
    # 雇工「本人任务」过滤位（H5-0 §1）：家人账号只按果园切，不按人切；
    # 启用雇工需新决策，届时在此叠加 employee_id 过滤，出参契约不变。


async def create_task(
    session: AsyncSession, user: AuthedUser, payload: WorkTaskIn
) -> WorkTask:
    if payload.status not in ("planned", "assigned"):
        raise BizError(
            PROD_STATUS_TRANSITION_INVALID,
            "新建任务只能为 planned 或 assigned",
        )
    plot = await require_plot(session, payload.plot_id)
    ensure_farm_scope(user, plot.farm_id)
    if payload.plan_id:
        plan = await require_plan(session, payload.plan_id)
        ensure_farm_scope(user, plan.farm_id)
        _ensure_plan_matches_plot(plan, plot_id=plot.id, farm_id=plot.farm_id)
    if payload.assignee_id:
        await require_employee(session, payload.assignee_id)
    if payload.status == "assigned" and not payload.assignee_id:
        raise BizError(VALIDATION_ERROR, "状态 assigned 必须指定负责人")
    data = payload.model_dump()
    data["farm_id"] = plot.farm_id
    task = WorkTask(**data)
    session.add(task)
    await session.flush()
    return task


async def get_task(
    session: AsyncSession,
    user: AuthedUser,
    task_id: str,
    *,
    for_update: bool = False,
) -> WorkTask:
    task = await repo.get_task(session, task_id, for_update=for_update)
    if task is None:
        if user.farm_id is None:
            raise BizError(PROD_TASK_NOT_FOUND, f"农事任务不存在：{task_id}")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "农事任务不存在或不属于当前果园")
    ensure_farm_scope(user, task.farm_id)
    return task


async def update_task(
    session: AsyncSession, user: AuthedUser, task_id: str, payload: WorkTaskUpdate
) -> WorkTask:
    task = await get_task(session, user, task_id, for_update=True)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=TASK_UPDATE_NULLABLE)

    if "plot_id" in data and data["plot_id"] != task.plot_id:
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)
        if await repo.count_task_reports(session, task.id) or await repo.count_task_records(
            session, task.id
        ):
            raise BizError(PROD_TASK_HAS_RECORDS, "任务已有上报/作业记录，不能更换地块")
        data["farm_id"] = plot.farm_id
    elif data.get("plot_id"):
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)

    if data.get("assignee_id"):
        await require_employee(session, data["assignee_id"])

    final_plot_id = data.get("plot_id", task.plot_id)
    final_farm_id = data.get("farm_id", task.farm_id)
    final_plan_id = data["plan_id"] if "plan_id" in data else task.plan_id
    if final_plan_id:
        plan = await require_plan(session, final_plan_id)
        ensure_farm_scope(user, plan.farm_id)
        _ensure_plan_matches_plot(plan, plot_id=final_plot_id, farm_id=final_farm_id)

    new_status = data.pop("status", None) if "status" in data else None
    for field, value in data.items():
        setattr(task, field, value)
    if new_status is not None:
        apply_task_status(task, new_status)
    else:
        ensure_assignee_for_status(task)
    await session.flush()
    return task


async def delete_task(session: AsyncSession, user: AuthedUser, task_id: str) -> None:
    task = await get_task(session, user, task_id, for_update=True)
    if await repo.count_task_reports(session, task.id) or await repo.count_task_records(
        session, task.id
    ):
        raise BizError(PROD_TASK_HAS_RECORDS, "任务已有上报或作业记录，禁止删除")
    await session.delete(task)
    await session.flush()
