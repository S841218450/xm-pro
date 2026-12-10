"""masterdata 模块业务：果园/地块/品种 CRUD 与软删。

约定：service 只组装与校验，flush 落库不 commit（由 get_session 统一提交）；
软删后资源视为不存在（查询侧统一过滤）。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import (
    MD_FARM_HAS_PLOTS,
    MD_NAME_EXISTS,
    MD_NOT_FOUND,
    MD_REF_NOT_FOUND,
)
from app.core.exceptions import BizError
from app.core.utils import utc_now

from . import repo
from .models import CropVariety, Farm, Plot
from .schemas import (
    FarmIn,
    FarmQuery,
    FarmUpdate,
    PlotIn,
    PlotQuery,
    PlotUpdate,
    VarietyIn,
    VarietyQuery,
    VarietyUpdate,
)


def _not_found(entity: str) -> BizError:
    return BizError(MD_NOT_FOUND, f"{entity}不存在或已删除")


# ---- 果园 ----


async def list_farms(session: AsyncSession, q: FarmQuery) -> tuple[list[Farm], int]:
    return await repo.list_farms(
        session, keyword=q.keyword, limit=q.page_size, offset=q.offset
    )


async def create_farm(session: AsyncSession, payload: FarmIn) -> Farm:
    if await repo.farm_name_exists(session, payload.name):
        raise BizError(MD_NAME_EXISTS, f"果园名称已存在：{payload.name}")
    farm = Farm(**payload.model_dump())
    session.add(farm)
    await session.flush()
    return farm


async def get_farm(session: AsyncSession, farm_id: str) -> Farm:
    farm = await repo.get_farm(session, farm_id)
    if farm is None:
        raise _not_found("果园")
    return farm


async def update_farm(session: AsyncSession, farm_id: str, payload: FarmUpdate) -> Farm:
    farm = await get_farm(session, farm_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != farm.name:
        if await repo.farm_name_exists(session, data["name"], exclude_id=farm.id):
            raise BizError(MD_NAME_EXISTS, f"果园名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(farm, field, value)
    await session.flush()
    return farm


async def delete_farm(session: AsyncSession, farm_id: str) -> None:
    farm = await get_farm(session, farm_id)
    if await repo.count_active_plots(session, farm_id) > 0:
        raise BizError(MD_FARM_HAS_PLOTS, "果园下仍有未删除地块，请先处理地块")
    farm.deleted_at = utc_now()
    await session.flush()


# ---- 地块 ----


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
        raise _not_found("地块")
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


# ---- 品种 ----


async def list_varieties(
    session: AsyncSession, q: VarietyQuery
) -> tuple[list[CropVariety], int]:
    return await repo.list_varieties(
        session, keyword=q.keyword, limit=q.page_size, offset=q.offset
    )


async def create_variety(session: AsyncSession, payload: VarietyIn) -> CropVariety:
    if await repo.variety_name_exists(session, payload.name):
        raise BizError(MD_NAME_EXISTS, f"品种名称已存在：{payload.name}")
    variety = CropVariety(**payload.model_dump())
    session.add(variety)
    await session.flush()
    return variety


async def get_variety(session: AsyncSession, variety_id: str) -> CropVariety:
    variety = await repo.get_variety(session, variety_id)
    if variety is None:
        raise _not_found("品种")
    return variety


async def update_variety(
    session: AsyncSession, variety_id: str, payload: VarietyUpdate
) -> CropVariety:
    variety = await get_variety(session, variety_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != variety.name:
        if await repo.variety_name_exists(session, data["name"], exclude_id=variety.id):
            raise BizError(MD_NAME_EXISTS, f"品种名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(variety, field, value)
    await session.flush()
    return variety


async def delete_variety(session: AsyncSession, variety_id: str) -> None:
    variety = await get_variety(session, variety_id)
    variety.deleted_at = utc_now()
    await session.flush()
