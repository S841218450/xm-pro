"""果园业务：校验 + 编排，flush 不 commit。

数据范围（H5-0）：范围账号（farm_id 非空）只见本果园，详情/更新/删除越权
统一 1106；果园是范围本身，范围账号不可新建果园（防绕过范围注入）；
全局账号（farm_id 空）行为不变。
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    AUTH_FORBIDDEN,
    MD_FARM_HAS_PLOTS,
    MD_NAME_EXISTS,
    SCOPE_NOT_FOUND,
)
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.core.validation import reject_null_fields
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope, scoped_farm_id

from .. import repo
from ..models import Farm
from ..schemas import FarmIn, FarmQuery, FarmUpdate
from ._common import not_found

FARM_UPDATE_NULLABLE = frozenset({"area_mu", "address", "contact"})


async def list_farms(
    session: AsyncSession, user: AuthedUser, q: FarmQuery
) -> tuple[list[Farm], int]:
    return await repo.list_farms(
        session,
        keyword=q.keyword,
        farm_id=scoped_farm_id(user),
        limit=q.page_size,
        offset=q.offset,
    )


async def create_farm(session: AsyncSession, user: AuthedUser, payload: FarmIn) -> Farm:
    if user.farm_id is not None:
        # 果园是范围的根：范围账号越出果园建园即绕过范围注入，直接拒绝
        raise BizError(AUTH_FORBIDDEN, "果园范围账号不可新建果园", http_status=403)
    if await repo.farm_name_exists(session, payload.name):
        raise BizError(MD_NAME_EXISTS, f"果园名称已存在：{payload.name}")
    farm = Farm(**payload.model_dump())
    session.add(farm)
    await session.flush()
    return farm


async def get_farm(session: AsyncSession, user: AuthedUser, farm_id: str) -> Farm:
    farm = await repo.get_farm(session, farm_id)
    if farm is None:
        if user.farm_id is None:
            raise not_found("果园")
        # 范围账号：不存在与不属于统一 1106，不泄露存在性（H5-0 §1）
        raise BizError(SCOPE_NOT_FOUND, "果园不存在或不属于当前用户")
    ensure_farm_scope(user, farm.id)
    return farm


async def update_farm(
    session: AsyncSession, user: AuthedUser, farm_id: str, payload: FarmUpdate
) -> Farm:
    farm = await get_farm(session, user, farm_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=FARM_UPDATE_NULLABLE)
    if "name" in data and data["name"] != farm.name:
        if await repo.farm_name_exists(session, data["name"], exclude_id=farm.id):
            raise BizError(MD_NAME_EXISTS, f"果园名称已存在：{data['name']}")
    for field, value in data.items():
        setattr(farm, field, value)
    await session.flush()
    return farm


async def delete_farm(session: AsyncSession, user: AuthedUser, farm_id: str) -> None:
    farm = await get_farm(session, user, farm_id)
    if await repo.count_active_plots(session, farm.id) > 0:
        raise BizError(MD_FARM_HAS_PLOTS, "果园下仍有未删除地块，请先处理地块")
    farm.deleted_at = utc_now()
    await session.flush()
