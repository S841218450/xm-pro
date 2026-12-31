"""采集计划业务：CRUD、停用、手动触发。"""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    DECISION_COLLECT_DISABLED,
    DECISION_PLAN_NOT_FOUND,
)
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.modules.system import queue

from .. import repo
from ..constants import collect_job_type
from ..cooldown import CooldownStore
from ..models import CollectPlan
from ..ops.settings import get_setting
from ..schemas import (
    PlanDetailOut,
    PlanIn,
    PlanOut,
    PlanQuery,
    PlanUpdate,
    TriggerResultOut,
)
from ._common import build_subtask, plan_detail_out, plan_out, subtask_out


async def list_plans(session: AsyncSession, q: PlanQuery) -> tuple[list[PlanOut], int]:
    plans, total = await repo.list_plans(
        session, keyword=q.keyword, enabled=q.enabled, limit=q.page_size, offset=q.offset
    )
    counts = await repo.count_subtasks(session, [plan.id for plan in plans])
    return [plan_out(plan, counts.get(plan.id, 0)) for plan in plans], total


async def get_plan_detail(session: AsyncSession, plan_id: str) -> PlanDetailOut:
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        raise BizError(DECISION_PLAN_NOT_FOUND, "采集计划不存在")
    subtasks = [subtask_out(subtask) for subtask in await repo.list_subtasks(session, plan_id)]
    return plan_detail_out(plan, subtasks)


async def create_plan(session: AsyncSession, payload: PlanIn) -> PlanDetailOut:
    plan = CollectPlan(
        name=payload.name,
        mode=payload.mode,
        interval_seconds=payload.interval_seconds,
        retry_cap=payload.retry_cap,
        window_from=payload.window_from,
        window_to=payload.window_to,
        skip_probability=payload.skip_probability,
        remark=payload.remark,
        target_kind=payload.target_kind,
        target_intent=payload.target_intent,
        enabled=True,
    )
    session.add(plan)
    await session.flush()

    _assert_unique_collectors(payload)
    for sub in payload.subtasks:
        session.add(build_subtask(plan.id, sub))
    await session.flush()
    return await get_plan_detail(session, plan.id)


def _assert_unique_collectors(payload: PlanIn) -> None:
    codes = [sub.collector_code for sub in payload.subtasks]
    duplicates = {code for code in codes if codes.count(code) > 1}
    if duplicates:
        raise BizError(
            COLLECT_COLLECTOR_NOT_FOUND,
            f"同一计划内采集器不能重复：{'、'.join(sorted(duplicates))}",
        )


async def update_plan(session: AsyncSession, plan_id: str, payload: PlanUpdate) -> PlanDetailOut:
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        raise BizError(DECISION_PLAN_NOT_FOUND, "采集计划不存在")

    data = payload.model_dump(exclude_unset=True, exclude={"subtasks"})
    for name, value in data.items():
        setattr(plan, name, value)
    await session.flush()

    if payload.subtasks is not None:
        _assert_unique_collectors(PlanIn(name=plan.name, subtasks=payload.subtasks))
        now = utc_now()
        for old in await repo.list_subtasks(session, plan_id):
            old.deleted_at = now  # 软删：保留历史 run 的外键引用
            old.enabled = False
        await session.flush()
        for sub in payload.subtasks:
            session.add(build_subtask(plan.id, sub))
        await session.flush()

    return await get_plan_detail(session, plan_id)


async def disable_plan(session: AsyncSession, plan_id: str) -> None:
    """停用而非物理删除：历史 run 仍需可追溯。"""
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        raise BizError(DECISION_PLAN_NOT_FOUND, "采集计划不存在")
    plan.enabled = False
    await session.flush()


async def trigger_plan(
    session: AsyncSession, plan_id: str, cooldown: CooldownStore
) -> TriggerResultOut:
    """手动触发：每个启用的子任务入队一条 run；平台冷却中则跳过。"""
    plan = await repo.get_plan(session, plan_id)
    if plan is None:
        raise BizError(DECISION_PLAN_NOT_FOUND, "采集计划不存在")
    if not plan.enabled:
        raise BizError(DECISION_PLAN_NOT_FOUND, "采集计划已停用")
    setting = await get_setting(session)
    if not setting.enabled:
        raise BizError(DECISION_COLLECT_DISABLED, "采集已关闭：先打开采集总开关")

    batch = uuid4().hex[:12]
    result = TriggerResultOut()
    for subtask in await repo.list_subtasks(session, plan_id):
        if not subtask.enabled:
            continue
        if subtask.collector_code in setting.disabled_collectors:
            result.skipped.append(subtask.collector_code)
            continue
        if await cooldown.active(subtask.collector_code):
            result.skipped.append(subtask.collector_code)
            continue
        try:
            async with session.begin_nested():
                run = await queue.enqueue(
                    session,
                    type_=collect_job_type(subtask.collector_type),
                    payload={"subtask_id": subtask.id, "batch": batch},
                    scope_key=subtask.collector_code,
                    dedupe_key=f"collect:{subtask.id}:{batch}",
                )
            result.run_ids.append(run.id)
        except IntegrityError:
            result.skipped.append(subtask.collector_code)
    return result
