"""果园路由：路径前缀由上层聚合注入，此处只写资源内路径。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import FarmIn, FarmOut, FarmQuery, FarmUpdate
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/farms", response_model=Envelope[PageData[FarmOut]], summary="果园列表")
async def list_farms(
    q: Annotated[FarmQuery, Depends()], session: SessionDep, user: CanRead
) -> Envelope[PageData[FarmOut]]:
    rows, total = await service.list_farms(session, user, q)
    items = [FarmOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/farms/{farm_id}", response_model=Envelope[FarmOut], summary="果园详情")
async def get_farm(farm_id: str, session: SessionDep, user: CanRead) -> Envelope[FarmOut]:
    farm = await service.get_farm(session, user, farm_id)
    return ok(FarmOut.model_validate(farm))


@router.post("/farms", response_model=Envelope[FarmOut], summary="新建果园")
async def create_farm(payload: FarmIn, session: SessionDep, user: CanWrite) -> Envelope[FarmOut]:
    farm = await service.create_farm(session, user, payload)
    return ok(FarmOut.model_validate(farm), msg="已创建")


@router.put("/farms/{farm_id}", response_model=Envelope[FarmOut], summary="更新果园")
async def update_farm(
    farm_id: str, payload: FarmUpdate, session: SessionDep, user: CanWrite
) -> Envelope[FarmOut]:
    farm = await service.update_farm(session, user, farm_id, payload)
    return ok(FarmOut.model_validate(farm), msg="已更新")


@router.delete("/farms/{farm_id}", response_model=Envelope[None], summary="删除果园（软删）")
async def delete_farm(farm_id: str, session: SessionDep, user: CanWrite) -> Envelope[None]:
    await service.delete_farm(session, user, farm_id)
    return ok(None, msg="已删除")
