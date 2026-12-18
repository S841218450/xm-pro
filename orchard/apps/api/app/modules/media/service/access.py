"""媒体读取与删除：归属校验、签名直出与临时删除。"""

from __future__ import annotations

import hmac
import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import AUTH_FORBIDDEN, SCOPE_NOT_FOUND, VALIDATION_ERROR
from app.core.http.exceptions import BizError
from app.core.storage import get_storage
from app.modules.auth.schemas import AuthedUser, ensure_farm_scope

from .. import repo
from ..models import MediaAsset
from .upload import local_signature


async def get_asset_or_scope(
    session: AsyncSession, user: AuthedUser, asset_id: str
) -> MediaAsset:
    asset = await repo.get_asset(session, asset_id)
    if asset is None:
        raise BizError(SCOPE_NOT_FOUND, "媒体不存在或不属于当前果园")
    ensure_farm_scope(user, asset.farm_id)
    return asset


async def get_local_asset(session: AsyncSession, asset_id: str) -> MediaAsset:
    """签名直出取资产：仅本地存储走 raw；不存在或非本地一律按不存在处理。"""
    asset = await repo.get_asset(session, asset_id)
    if asset is None or asset.storage != "local":
        raise BizError(SCOPE_NOT_FOUND, "媒体不存在或不属于当前果园")
    return asset


async def delete_asset(session: AsyncSession, user: AuthedUser, asset_id: str) -> None:
    """仅上传者本人可删临时媒体；已绑定或他人上传一律拒绝。"""
    asset = await get_asset_or_scope(session, user, asset_id)
    if asset.status != "temp":
        raise BizError(VALIDATION_ERROR, "媒体已绑定业务记录，不可删除")
    if asset.uploaded_by != user.id:
        raise BizError(SCOPE_NOT_FOUND, "只能删除本人上传的媒体")
    await get_storage(asset.storage).delete(asset.object_key)
    await session.delete(asset)
    await session.flush()


def verify_raw_signature(asset_id: str, exp: int, sig: str) -> None:
    """校验本地 raw 链接签名与有效期；失败 HTTP 403。"""
    if exp < int(time.time()):
        raise BizError(AUTH_FORBIDDEN, "媒体链接已过期", http_status=403)
    if not hmac.compare_digest(local_signature(asset_id, exp), sig):
        raise BizError(AUTH_FORBIDDEN, "媒体链接签名无效", http_status=403)


async def read_raw(asset: MediaAsset) -> bytes:
    return await get_storage(asset.storage).read(asset.object_key)


__all__ = [
    "delete_asset",
    "get_asset_or_scope",
    "get_local_asset",
    "read_raw",
    "verify_raw_signature",
]
