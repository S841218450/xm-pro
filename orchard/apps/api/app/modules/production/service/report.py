"""任务上报业务：追加事件、推进任务进度、绑定照片与材料（flush 不 commit）。"""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    PROD_REF_NOT_FOUND,
    PROD_REPORT_CONFLICT,
    PROD_TASK_ALREADY_DONE,
)
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.modules.auth.schemas import AuthedUser
from app.modules.masterdata import service as masterdata_service
from app.modules.media import service as media_service
from app.modules.media.models import MediaAsset

from .. import repo
from ..models import TaskReport, WorkRecord, WorkTask
from ..schemas import TaskReportIn, TaskReportQuery
from ._task_rules import apply_task_status
from .task import get_task

PHOTO_KIND = "task_photo"
PHOTO_LIMIT = 3


def _before(left: datetime, right: datetime) -> bool:
    """比较两个时间；SQLite 回无时区值时按 UTC 补齐。"""
    if left.tzinfo is None:
        left = left.replace(tzinfo=UTC)
    if right.tzinfo is None:
        right = right.replace(tzinfo=UTC)
    return left < right


async def report_task(
    session: AsyncSession, user: AuthedUser, task_id: str, payload: TaskReportIn
) -> tuple[TaskReport, WorkTask, list[MediaAsset]]:
    """一次上报：写事件 + 材料 + 照片绑定，并把任务推进到 doing/done。"""
    task = await get_task(session, user, task_id, for_update=True)
    if task.status == "canceled":
        raise BizError(PROD_TASK_ALREADY_DONE, "任务已取消，不可再上报")
    if task.status == "done":
        offline = (
            payload.reported_at is not None
            and task.done_at is not None
            and _before(payload.reported_at, task.done_at)
        )
        if offline:
            raise BizError(PROD_REPORT_CONFLICT, "离线补传与线上状态冲突，请刷新后确认")
        raise BizError(PROD_TASK_ALREADY_DONE, "任务已完成，不可重复上报")
    progress = 100 if payload.complete else payload.progress
    if progress < task.progress:
        raise BizError(PROD_REPORT_CONFLICT, "上报进度低于线上进度，请刷新后确认")

    operator_id = payload.operator_employee_id or user.employee_id
    if operator_id:
        await masterdata_service.ensure_active_employee(
            session, operator_id, error_code=PROD_REF_NOT_FOUND
        )
    assets = await media_service.require_bindable(
        session, user, payload.photo_asset_ids, kind=PHOTO_KIND, limit=PHOTO_LIMIT
    )

    reported_at = payload.reported_at or utc_now()
    report = TaskReport(
        farm_id=task.farm_id,
        task_id=task.id,
        progress=progress,
        effect=payload.effect,
        effect_note=payload.effect_note,
        note=payload.note,
        operator_employee_id=operator_id,
        reported_at=reported_at,
        source="manual",
    )
    session.add(report)
    await session.flush()
    await media_service.bind_assets(
        session, assets, ref_type="task_report", ref_id=report.id
    )

    for item in payload.materials:
        session.add(
            WorkRecord(
                farm_id=task.farm_id,
                plot_id=task.plot_id,
                task_id=task.id,
                kind=item.kind,
                material_name=item.material_name,
                quantity=item.quantity,
                unit=item.unit,
                amount=item.amount,
                effect=payload.effect,
                operator_employee_id=operator_id,
                operated_at=reported_at,
                note=payload.note,
            )
        )

    if progress >= 100:
        apply_task_status(task, "done", now=reported_at)
    else:
        if task.status != "doing":
            apply_task_status(task, "doing", now=reported_at)
        task.progress = progress
    await session.flush()
    return report, task, assets


async def list_task_reports(
    session: AsyncSession, user: AuthedUser, task_id: str, q: TaskReportQuery
) -> tuple[list[TaskReport], int]:
    """上报历史：先按任务做归属校验，再分页返回（不内嵌材料）。"""
    await get_task(session, user, task_id)
    return await repo.list_reports(
        session, task_id=task_id, limit=q.page_size, offset=q.offset
    )
