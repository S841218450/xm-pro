"""地块业务：校验 + 编排，flush 不 commit。

数据范围（H5-0）：范围账号（farm_id 非空）列表强制注入果园过滤（查询参数
不得放宽）、新建只能落本果园，详情/更新/删除越权统一 1106；
全局账号（farm_id 空）行为不变。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import MD_NAME_EXISTS, MD_REF_NOT_FOUND, SCOPE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope

from .. import repo
from ..models import Plot
from ..schemas import PlotIn, PlotQuery, PlotUpdate
from ._common import not_found

PLOT_UPDATE_NULLABLE = frozenset({"area_mu", "boundary_geojson", "soil_type"})


async def list_plots(
    session: AsyncSession, user: AuthedUser, q: PlotQuery
) -> tuple[list[Plot], int]:
    # 范围账号强制本果园，查询参数不得放宽（H5-0 §1 强制点）
    farm_filter = user.farm_id if user.farm_id is not None else q.farm_id
    return await repo.list_plots(
        session, keyword=q.keyword, farm_id=farm_filter, limit=q.page_size, offset=q.offset
    )


async def create_plot(session: AsyncSession, user: AuthedUser, payload: PlotIn) -> Plot:
    if await repo.get_farm(session, payload.farm_id) is None:
        raise BizError(MD_REF_NOT_FOUND, "所属果园不存在")
    ensure_farm_scope(user, payload.farm_id)
    if await repo.plot_name_exists(session, payload.farm_id, payload.name):
        raise BizError(MD_NAME_EXISTS, f"该果园下地块名称已存在：{payload.name}")
    plot = Plot(**payload.model_dump())
    session.add(plot)
    await session.flush()
    return plot


async def get_plot(session: AsyncSession, user: AuthedUser, plot_id: str) -> Plot:
    plot = await repo.get_plot(session, plot_id)
    if plot is None:
        if user.farm_id is None:
            raise not_found("地块")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "地块不存在或不属于当前果园")
    ensure_farm_scope(user, plot.farm_id)
    return plot


async def update_plot(
    session: AsyncSession, user: AuthedUser, plot_id: str, payload: PlotUpdate
) -> Plot:
    plot = await get_plot(session, user, plot_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=PLOT_UPDATE_NULLABLE)
    if "name" in data and data["name"] != plot.name:
        if await repo.plot_name_exists(session, plot.farm_id, data["name"], exclude_id=plot.id):
            raise BizError(MD_NAME_EXISTS, f"该果园下地块名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(plot, field, value)
    await session.flush()
    return plot


async def delete_plot(session: AsyncSession, user: AuthedUser, plot_id: str) -> None:
    plot = await get_plot(session, user, plot_id)
    plot.deleted_at = utc_now()
    await session.flush()
