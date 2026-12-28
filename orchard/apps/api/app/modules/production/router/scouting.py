"""巡园/病虫害记录路由：列表、详情、创建、更新、删除。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    ScoutingRecordDetailOut,
    ScoutingRecordIn,
    ScoutingRecordOut,
    ScoutingRecordQuery,
    ScoutingRecordUpdate,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get(
    "/scouting-records",
    response_model=Envelope[PageData[ScoutingRecordOut]],
    summary="巡园记录列表",
)
async def list_scouting_records(
    q: Annotated[ScoutingRecordQuery, Depends()],
    session: SessionDep,
    user: CanRead,
) -> Envelope[PageData[ScoutingRecordOut]]:
    rows, total = await service.list_scouting_records(session, user, q)
    items = [ScoutingRecordOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get(
    "/scouting-records/{record_id}",
    response_model=Envelope[ScoutingRecordDetailOut],
    summary="巡园记录详情",
)
async def get_scouting_record(
    record_id: str, session: SessionDep, user: CanRead
) -> Envelope[ScoutingRecordDetailOut]:
    record = await service.get_scouting_record(session, user, record_id)
    return ok(ScoutingRecordDetailOut.model_validate(record))


@router.post(
    "/scouting-records",
    response_model=Envelope[ScoutingRecordDetailOut],
    summary="新建巡园记录",
)
async def create_scouting_record(
    payload: ScoutingRecordIn, session: SessionDep, user: CanWrite
) -> Envelope[ScoutingRecordDetailOut]:
    record = await service.create_scouting_record(session, user, payload)
    return ok(ScoutingRecordDetailOut.model_validate(record), msg="已创建")


@router.put(
    "/scouting-records/{record_id}",
    response_model=Envelope[ScoutingRecordDetailOut],
    summary="更新巡园记录",
)
async def update_scouting_record(
    record_id: str, payload: ScoutingRecordUpdate, session: SessionDep, user: CanWrite
) -> Envelope[ScoutingRecordDetailOut]:
    record = await service.update_scouting_record(session, user, record_id, payload)
    return ok(ScoutingRecordDetailOut.model_validate(record), msg="已更新")


@router.delete(
    "/scouting-records/{record_id}",
    response_model=Envelope[None],
    summary="删除巡园记录",
)
async def delete_scouting_record(
    record_id: str, session: SessionDep, user: CanWrite
) -> Envelope[None]:
    await service.delete_scouting_record(session, user, record_id)
    return ok(None, msg="已删除")
