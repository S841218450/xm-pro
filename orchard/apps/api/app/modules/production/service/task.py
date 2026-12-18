"""农事排产业务：推导 farm_id、校验计划/负责人、编排 CRUD（flush 不 commit）。

数据范围（H5-0）：范围账号（farm_id 非空）的列表注入果园过滤，
详情/更新/删除校验资源归属，越权统一 1106；全局账号（farm_id 空）行为不变。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import PROD_TASK_NOT_FOUND, SCOPE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import WorkTask
from ..schemas import WorkTaskIn, WorkTaskQuery, WorkTaskUpdate
from ._common import require_employee, require_plan, require_plot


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
    plot = await require_plot(session, payload.plot_id)
    ensure_farm_scope(user, plot.farm_id)
    if payload.plan_id:
        await require_plan(session, payload.plan_id)
    if payload.assignee_id:
        await require_employee(session, payload.assignee_id)
    data = payload.model_dump()
    data["farm_id"] = plot.farm_id
    task = WorkTask(**data)
    session.add(task)
    await session.flush()
    return task


async def get_task(session: AsyncSession, user: AuthedUser, task_id: str) -> WorkTask:
    task = await repo.get_task(session, task_id)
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
    task = await get_task(session, user, task_id)
    data = payload.model_dump(exclude_unset=True)
    if data.get("plot_id"):
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)
        data["farm_id"] = plot.farm_id
    if data.get("plan_id"):
        await require_plan(session, data["plan_id"])
    if data.get("assignee_id"):
        await require_employee(session, data["assignee_id"])
    for field, value in data.items():
        setattr(task, field, value)
    if task.status == "done" and task.done_at is None:
        task.done_at = utc_now()
    await session.flush()
    return task


async def delete_task(session: AsyncSession, user: AuthedUser, task_id: str) -> None:
    task = await get_task(session, user, task_id)
    await session.delete(task)
    await session.flush()
