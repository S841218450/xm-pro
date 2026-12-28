"""巡园/病虫害记录业务：推导 farm_id、编排 CRUD（flush 不 commit）。

数据范围（H5-0）：范围账号（farm_id 非空）的列表注入果园过滤，
详情/更新/删除校验资源归属，越权统一 1106；全局账号（farm_id 空）行为不变。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import PROD_SCOUTING_NOT_FOUND, SCOPE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import ScoutingRecord
from ..schemas import (
    ScoutingRecordIn,
    ScoutingRecordQuery,
    ScoutingRecordUpdate,
)
from ._common import require_plot

SCOUTING_UPDATE_NULLABLE = frozenset({"note"})


async def list_scouting_records(
    session: AsyncSession, user: AuthedUser, q: ScoutingRecordQuery
) -> tuple[list[ScoutingRecord], int]:
    return await repo.list_scouting_records(
        session,
        keyword=q.keyword,
        plot_id=q.plot_id,
        severity=q.severity,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )


async def create_scouting_record(
    session: AsyncSession, user: AuthedUser, payload: ScoutingRecordIn
) -> ScoutingRecord:
    plot = await require_plot(session, payload.plot_id)
    ensure_farm_scope(user, plot.farm_id)
    data = payload.model_dump()
    data["farm_id"] = plot.farm_id
    record = ScoutingRecord(**data)
    session.add(record)
    await session.flush()
    return record


async def get_scouting_record(
    session: AsyncSession, user: AuthedUser, record_id: str
) -> ScoutingRecord:
    record = await repo.get_scouting_record(session, record_id)
    if record is None:
        if user.farm_id is None:
            raise BizError(PROD_SCOUTING_NOT_FOUND, f"巡园记录不存在：{record_id}")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "巡园记录不存在或不属于当前果园")
    ensure_farm_scope(user, record.farm_id)
    return record


async def update_scouting_record(
    session: AsyncSession, user: AuthedUser, record_id: str, payload: ScoutingRecordUpdate
) -> ScoutingRecord:
    record = await get_scouting_record(session, user, record_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=SCOUTING_UPDATE_NULLABLE)
    if data.get("plot_id"):
        plot = await require_plot(session, data["plot_id"])
        ensure_farm_scope(user, plot.farm_id)
        data["farm_id"] = plot.farm_id
    for field, value in data.items():
        setattr(record, field, value)
    await session.flush()
    return record


async def delete_scouting_record(
    session: AsyncSession, user: AuthedUser, record_id: str
) -> None:
    record = await get_scouting_record(session, user, record_id)
    await session.delete(record)
    await session.flush()
