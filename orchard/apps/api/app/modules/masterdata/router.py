"""masterdata 模块路由：果园/地块/品种 CRUD（M0 主数据闭环）。

路径前缀 /api/admin/masterdata/*；全部需登录，读写分别挂 masterdata:read /
masterdata:write 权限码（见 core/permissions.py）。
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import PageData, page_data
from app.core.permissions import MASTERDATA_READ, MASTERDATA_WRITE
from app.core.response import Envelope, ok
from app.db.session import get_session
from app.modules.auth.deps import AuthedUser, require_permission

from . import service
from .schemas import (
    FarmIn,
    FarmOut,
    FarmQuery,
    FarmUpdate,
    PlotIn,
    PlotOut,
    PlotQuery,
    PlotUpdate,
    VarietyIn,
    VarietyOut,
    VarietyQuery,
    VarietyUpdate,
)

router = APIRouter(prefix="/admin/masterdata", tags=["masterdata"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CanRead = Annotated[AuthedUser, Depends(require_permission(MASTERDATA_READ))]
CanWrite = Annotated[AuthedUser, Depends(require_permission(MASTERDATA_WRITE))]


# ---- 果园 ----


@router.get("/farms", response_model=Envelope[PageData[FarmOut]], summary="果园列表")
async def list_farms(
    q: Annotated[FarmQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[FarmOut]]:
    rows, total = await service.list_farms(session, q)
    items = [FarmOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/farms/{farm_id}", response_model=Envelope[FarmOut], summary="果园详情")
async def get_farm(farm_id: str, session: SessionDep, _user: CanRead) -> Envelope[FarmOut]:
    farm = await service.get_farm(session, farm_id)
    return ok(FarmOut.model_validate(farm))


@router.post("/farms", response_model=Envelope[FarmOut], summary="新建果园")
async def create_farm(payload: FarmIn, session: SessionDep, _user: CanWrite) -> Envelope[FarmOut]:
    farm = await service.create_farm(session, payload)
    return ok(FarmOut.model_validate(farm), msg="已创建")


@router.put("/farms/{farm_id}", response_model=Envelope[FarmOut], summary="更新果园")
async def update_farm(
    farm_id: str, payload: FarmUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[FarmOut]:
    farm = await service.update_farm(session, farm_id, payload)
    return ok(FarmOut.model_validate(farm), msg="已更新")


@router.delete("/farms/{farm_id}", response_model=Envelope[None], summary="删除果园（软删）")
async def delete_farm(farm_id: str, session: SessionDep, _user: CanWrite) -> Envelope[None]:
    await service.delete_farm(session, farm_id)
    return ok(None, msg="已删除")


# ---- 地块 ----


@router.get("/plots", response_model=Envelope[PageData[PlotOut]], summary="地块列表")
async def list_plots(
    q: Annotated[PlotQuery, Depends()], session: SessionDep, _user: CanRead
) -> Envelope[PageData[PlotOut]]:
    rows, total = await service.list_plots(session, q)
    items = [PlotOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/plots/{plot_id}", response_model=Envelope[PlotOut], summary="地块详情")
async def get_plot(plot_id: str, session: SessionDep, _user: CanRead) -> Envelope[PlotOut]:
    plot = await service.get_plot(session, plot_id)
    return ok(PlotOut.model_validate(plot))


@router.post("/plots", response_model=Envelope[PlotOut], summary="新建地块")
async def create_plot(payload: PlotIn, session: SessionDep, _user: CanWrite) -> Envelope[PlotOut]:
    plot = await service.create_plot(session, payload)
    return ok(PlotOut.model_validate(plot), msg="已创建")


@router.put("/plots/{plot_id}", response_model=Envelope[PlotOut], summary="更新地块")
async def update_plot(
    plot_id: str, payload: PlotUpdate, session: SessionDep, _user: CanWrite
) -> Envelope[PlotOut]:
    plot = await service.update_plot(session, plot_id, payload)
    return ok(PlotOut.model_validate(plot), msg="已更新")


@router.delete("/plots/{plot_id}", response_model=Envelope[None], summary="删除地块（软删）")
async def delete_plot(plot_id: str, session: SessionDep, _user: CanWrite) -> Envelope[None]:
    await service.delete_plot(session, plot_id)
    return ok(None, msg="已删除")


# ---- 品种 ----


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
