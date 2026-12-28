"""媒体绑定：业务落库前的归属/用途校验与 temp→bound 置位。"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import SCOPE_NOT_FOUND, VALIDATION_ERROR
from app.core.http.exceptions import BizError
from app.core.utils import utc_now
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope

from .. import repo
from ..models import MediaAsset


def _passed(value: datetime | None, now: datetime) -> bool:
    """判过期：SQLite 可能回 datetime 无时区，按 UTC 补齐后再比。"""
    if value is None:
        return False
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value < now


async def require_bindable(
    session: AsyncSession,
    user: AuthedUser,
    asset_ids: list[str],
    *,
    kind: str,
    limit: int,
) -> list[MediaAsset]:
    """业务绑定前校验：数量、归属、用途、未绑定且未过期。"""
    unique_ids = list(dict.fromkeys(asset_ids))
    if len(unique_ids) > limit:
        raise BizError(VALIDATION_ERROR, f"最多绑定 {limit} 个媒体")
    if not unique_ids:
        return []
    assets = await repo.list_assets(session, unique_ids)
    if len(assets) != len(unique_ids):
        raise BizError(SCOPE_NOT_FOUND, "媒体不存在或不属于当前果园")
    now = utc_now()
    for asset in assets:
        ensure_farm_scope(user, asset.farm_id)
        if asset.kind != kind:
            raise BizError(VALIDATION_ERROR, "媒体用途不匹配")
        if asset.status != "temp":
            raise BizError(VALIDATION_ERROR, "媒体已绑定，请重新上传")
        if _passed(asset.expires_at, now):
            raise BizError(VALIDATION_ERROR, "媒体已过期，请重新上传")
    return assets


async def bind_assets(
    session: AsyncSession,
    assets: list[MediaAsset],
    *,
    ref_type: str,
    ref_id: str,
) -> None:
    """绑定到业务记录（同事务、条件更新）：只有 temp 能被本次绑定占用。"""
    for asset in assets:
        claimed = await repo.claim_temp_asset(
            session, asset.id, ref_type=ref_type, ref_id=ref_id
        )
        if not claimed:
            raise BizError(VALIDATION_ERROR, "媒体已被其他记录使用，请重新上传")
        asset.status = "bound"
        asset.ref_type = ref_type
        asset.ref_id = ref_id
        asset.expires_at = None


__all__ = ["bind_assets", "require_bindable"]
