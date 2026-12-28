"""地块路由：路径前缀由上层聚合注入，此处只写资源内路径。"""

from typing import Annotated

from fastapi import Depends

from app.core.http.pagination import PageData, page_data
from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router

from .. import service
from ..schemas import PlotIn, PlotOut, PlotQuery, PlotUpdate
from ._deps import CanRead, CanWrite, SessionDep

router = make_router()


@router.get("/plots", response_model=Envelope[PageData[PlotOut]], summary="地块列表")
async def list_plots(
    q: Annotated[PlotQuery, Depends()], session: SessionDep, user: CanRead
) -> Envelope[PageData[PlotOut]]:
    rows, total = await service.list_plots(session, user, q)
    items = [PlotOut.model_validate(row) for row in rows]
    return ok(page_data(items, total, q))


@router.get("/plots/{plot_id}", response_model=Envelope[PlotOut], summary="地块详情")
async def get_plot(plot_id: str, session: SessionDep, user: CanRead) -> Envelope[PlotOut]:
    plot = await service.get_plot(session, user, plot_id)
    return ok(PlotOut.model_validate(plot))


@router.post("/plots", response_model=Envelope[PlotOut], summary="新建地块")
async def create_plot(payload: PlotIn, session: SessionDep, user: CanWrite) -> Envelope[PlotOut]:
    plot = await service.create_plot(session, user, payload)
    return ok(PlotOut.model_validate(plot), msg="已创建")


@router.put("/plots/{plot_id}", response_model=Envelope[PlotOut], summary="更新地块")
async def update_plot(
    plot_id: str, payload: PlotUpdate, session: SessionDep, user: CanWrite
) -> Envelope[PlotOut]:
    plot = await service.update_plot(session, user, plot_id, payload)
    return ok(PlotOut.model_validate(plot), msg="已更新")


@router.delete("/plots/{plot_id}", response_model=Envelope[None], summary="删除地块（软删）")
async def delete_plot(plot_id: str, session: SessionDep, user: CanWrite) -> Envelope[None]:
    await service.delete_plot(session, user, plot_id)
    return ok(None, msg="已删除")
