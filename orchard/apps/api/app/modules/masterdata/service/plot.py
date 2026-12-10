"""地块业务：校验 + 编排，flush 不 commit。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import MD_NAME_EXISTS, MD_REF_NOT_FOUND
from app.core.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..models import Plot
from ..schemas import PlotIn, PlotQuery, PlotUpdate
from ._common import not_found


async def list_plots(session: AsyncSession, q: PlotQuery) -> tuple[list[Plot], int]:
    return await repo.list_plots(
        session, keyword=q.keyword, farm_id=q.farm_id, limit=q.page_size, offset=q.offset
    )


async def create_plot(session: AsyncSession, payload: PlotIn) -> Plot:
    if await repo.get_farm(session, payload.farm_id) is None:
        raise BizError(MD_REF_NOT_FOUND, "所属果园不存在")
    if await repo.plot_name_exists(session, payload.farm_id, payload.name):
        raise BizError(MD_NAME_EXISTS, f"该果园下地块名称已存在：{payload.name}")
    plot = Plot(**payload.model_dump())
    session.add(plot)
    await session.flush()
    return plot


async def get_plot(session: AsyncSession, plot_id: str) -> Plot:
    plot = await repo.get_plot(session, plot_id)
    if plot is None:
        raise not_found("地块")
    return plot


async def update_plot(session: AsyncSession, plot_id: str, payload: PlotUpdate) -> Plot:
    plot = await get_plot(session, plot_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != plot.name:
        if await repo.plot_name_exists(session, plot.farm_id, data["name"], exclude_id=plot.id):
            raise BizError(MD_NAME_EXISTS, f"该果园下地块名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(plot, field, value)
    await session.flush()
    return plot


async def delete_plot(session: AsyncSession, plot_id: str) -> None:
    plot = await get_plot(session, plot_id)
    plot.deleted_at = utc_now()
    await session.flush()
