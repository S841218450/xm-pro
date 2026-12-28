"""品种路由：路径前缀由上层聚合注入，此处只写资源内路径。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import VarietyIn, VarietyOut, VarietyQuery, VarietyUpdate
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/varieties", response_model=Envelope[PageData[VarietyOut]], summary="品种列表")
async def list_varieties(
    q: Annotated[VarietyQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[VarietyOut]]:
    rows, total = await service.list_varieties(session, q)
    items = [VarietyOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/varieties/{variety_id}", response_model=Envelope[VarietyOut], summary="品种详情")
async def get_variety(
    variety_id: str, session: SessionDep, _user: CanRead
) -> Envelope[VarietyOut]:
    variety = await service.get_variety(session, variety_id)
    return ok(VarietyOut.model_validate(variety))


@router.post("/varieties", response_model=Envelope[VarietyOut], summary="新建品种")
async def create_variety(
    payload: VarietyIn, session: SessionDep, _user: CanWrite
) -> Envelope[VarietyOut]:
    variety = await service.create_variety(session, payload)
    return ok(VarietyOut.model_validate(variety), msg="已创建")


@router.put("/varieties/{variety_id}", response_model=Envelope[VarietyOut], summary="更新品种")
async def update_variety(
    variety_id: str, payload: VarietyUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[VarietyOut]:
    variety = await service.update_variety(session, variety_id, payload)
    return ok(VarietyOut.model_validate(variety), msg="已更新")


@router.delete(
    "/varieties/{variety_id}", response_model=Envelope[None], summary="删除品种（软删）"
)
async def delete_variety(variety_id: str, session: SessionDep, _user: CanWrite) -> Envelope[None]:
    await service.delete_variety(session, variety_id)
    return ok(None, msg="已删除")
