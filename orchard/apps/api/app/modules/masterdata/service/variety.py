"""品种业务：校验 + 编排，flush 不 commit。"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import MD_NAME_EXISTS
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.core.validation import reject_null_fields

from .. import repo
from ..models import CropVariety
from ..schemas import VarietyIn, VarietyQuery, VarietyUpdate
from ._common import not_found

VARIETY_UPDATE_NULLABLE = frozenset({"category", "maturity_days", "remark"})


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
        raise not_found("品种")
    return variety


async def update_variety(
    session: AsyncSession, variety_id: str, payload: VarietyUpdate
) -> CropVariety:
    variety = await get_variety(session, variety_id)
    data = payload.model_dump(exclude_unset=True)
    reject_null_fields(data, nullable=VARIETY_UPDATE_NULLABLE)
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
