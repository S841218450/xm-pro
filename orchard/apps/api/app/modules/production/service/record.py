"""用药/施肥记录业务：推导 farm_id、校验操作人、编排 CRUD（flush 不 commit）。

只记录，不做安全间隔期校验、不生成剂量建议；`quantity` 全程 Decimal。
数据范围（H5-0）：范围账号（farm_id 非空）的列表注入果园过滤，
详情/更新/删除校验资源归属，越权统一 1106；全局账号（farm_id 空）行为不变；
操作人来自家人名单选择器，不硬绑登录账号。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    PROD_RECORD_FROM_TASK_REPORT,
    PROD_RECORD_NOT_FOUND,
    SCOPE_NOT_FOUND,
)
from app.core.http.exceptions import BizError
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import WorkRecord
from ..schemas import WorkRecordIn, WorkRecordQuery, WorkRecordUpdate
from ._common import require_operator, require_plot

WORK_RECORD_UPDATE_NULLABLE = frozenset({"amount", "operator_employee_id", "note"})


async def list_work_records(
    session: AsyncSession, user: AuthedUser, q: WorkRecordQuery
) -> tuple[list[WorkRecord], int]:
    return await repo.list_work_records(
        session,
        keyword=q.keyword,
        plot_id=q.plot_id,
        kind=q.kind,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )


async def create_work_record(
    session: AsyncSession, user: AuthedUser, payload: WorkRecordIn
) -> WorkRecord:
    plot = await require_plot(session, payload.plot_id)
    ensure_farm_scope(user, plot.farm_id)
    if payload.operator_employee_id:
        await require_operator(session, payload.operator_employee_id)
    data = payload.model_dump()
    data["farm_id"] = plot.farm_id
    record = WorkRecord(**data)
    session.add(record)
    await session.flush()
    return record


async def get_work_record(
    session: AsyncSession, user: AuthedUser, record_id: str
) -> WorkRecord:
    record = await repo.get_work_record(session, record_id)
    if record is None:
        if user.farm_id is None:
            raise BizError(PROD_RECORD_NOT_FOUND, f"用药/施肥记录不存在：{record_id}")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "用药/施肥记录不存在或不属于当前果园")
    ensure_farm_scope(user, record.farm_id)
    return record


async def update_work_record(
    session: AsyncSession, user: AuthedUser, record_id: str, payload: WorkRecordUpdate
) -> WorkRecord:
    record = await get_work_record(session, user, record_id)
    if record.task_id is not None:
        raise BizError(PROD_RECORD_FROM_TASK_REPORT, "任务上报产生的作业记录不可修改")
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=WORK_RECORD_UPDATE_NULLABLE)
    if data.get("plot_id"):
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)
        data["farm_id"] = plot.farm_id
    if data.get("operator_employee_id"):
        await require_operator(session, data["operator_employee_id"])
    for field, value in data.items():
        setattr(record, field, value)
    await session.flush()
    return record


async def delete_work_record(
    session: AsyncSession, user: AuthedUser, record_id: str
) -> None:
    record = await get_work_record(session, user, record_id)
    if record.task_id is not None:
        raise BizError(PROD_RECORD_FROM_TASK_REPORT, "任务上报产生的作业记录不可删除")
    await session.delete(record)
    await session.flush()
