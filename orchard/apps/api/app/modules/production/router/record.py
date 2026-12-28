"""用药/施肥记录路由：列表、详情、创建、更新、删除。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import (
    WorkRecordDetailOut,
    WorkRecordIn,
    WorkRecordOut,
    WorkRecordQuery,
    WorkRecordUpdate,
)
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get(
    "/work-records",
    response_model=Envelope[PageData[WorkRecordOut]],
    summary="用药/施肥记录列表",
)
async def list_work_records(
    q: Annotated[WorkRecordQuery, Depends()],
    session: SessionDep,
    user: CanRead,
) -> Envelope[PageData[WorkRecordOut]]:
    rows, total = await service.list_work_records(session, user, q)
    items = [WorkRecordOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get(
    "/work-records/{record_id}",
    response_model=Envelope[WorkRecordDetailOut],
    summary="用药/施肥记录详情",
)
async def get_work_record(
    record_id: str, session: SessionDep, user: CanRead
) -> Envelope[WorkRecordDetailOut]:
    record = await service.get_work_record(session, user, record_id)
    return ok(WorkRecordDetailOut.model_validate(record))


@router.post(
    "/work-records",
    response_model=Envelope[WorkRecordDetailOut],
    summary="新建用药/施肥记录",
)
async def create_work_record(
    payload: WorkRecordIn, session: SessionDep, user: CanWrite
) -> Envelope[WorkRecordDetailOut]:
    record = await service.create_work_record(session, user, payload)
    return ok(WorkRecordDetailOut.model_validate(record), msg="已创建")


@router.put(
    "/work-records/{record_id}",
    response_model=Envelope[WorkRecordDetailOut],
    summary="更新用药/施肥记录",
)
async def update_work_record(
    record_id: str, payload: WorkRecordUpdate, session: SessionDep, user: CanWrite
) -> Envelope[WorkRecordDetailOut]:
    record = await service.update_work_record(session, user, record_id, payload)
    return ok(WorkRecordDetailOut.model_validate(record), msg="已更新")


@router.delete(
    "/work-records/{record_id}",
    response_model=Envelope[None],
    summary="删除用药/施肥记录",
)
async def delete_work_record(
    record_id: str, session: SessionDep, user: CanWrite
) -> Envelope[None]:
    await service.delete_work_record(session, user, record_id)
    return ok(None, msg="已删除")
