"""媒体上传：策略校验、写存储与 URL 生成。"""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Sequence
from datetime import timedelta
from typing import Protocol
from urllib.parse import urlencode

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.http.error_codes import VALIDATION_ERROR
from app.core.http.exceptions import BizError
from app.core.snowflake import SnowflakeModule, snowflake_id
from app.core.storage import get_storage
from app.core.utils import utc_now
from app.modules.auth.schemas import AuthedUser

from ..models import MediaAsset
from ..policies import get_policy, validate_file
from ..schemas import MediaAssetOut, MediaUploadItemOut


class UploadSource(Protocol):
    """上传源最小面：路由层 UploadFile 结构化满足，业务层不依赖框架类型。"""

    filename: str | None
    content_type: str | None

    async def read(self) -> bytes: ...


def _signing_secret() -> str:
    return settings.media_signing_secret or settings.jwt_secret


def local_signature(asset_id: str, exp: int) -> str:
    """本地 raw URL 签名：HMAC-SHA256(asset_id:exp)，短期有效。"""
    message = f"{asset_id}:{exp}".encode()
    return hmac.new(_signing_secret().encode(), message, hashlib.sha256).hexdigest()


async def build_url(asset: MediaAsset) -> str:
    """按资产存储后端生成访问 URL：本地签名直出，COS 预签名。"""
    storage = get_storage(asset.storage)
    signed = await storage.presigned_url(asset.object_key, expires=settings.media_url_ttl_seconds)
    if signed:
        return signed
    exp = int(time.time()) + settings.media_url_ttl_seconds
    query = urlencode({"sig": local_signature(asset.id, exp), "exp": exp})
    return f"{settings.api_prefix}/media/{asset.id}/raw?{query}"


async def to_out(asset: MediaAsset) -> MediaAssetOut:
    return MediaAssetOut(
        id=asset.id,
        kind=asset.kind,
        content_type=asset.content_type,
        size_bytes=asset.size_bytes,
        url=await build_url(asset),
        status=asset.status,
        ref_type=asset.ref_type,
        ref_id=asset.ref_id,
        expires_at=asset.expires_at,
        created_at=asset.created_at,
    )


async def _store_one(
    session: AsyncSession, user: AuthedUser, policy_name: str, upload: UploadSource
) -> MediaAsset:
    policy = get_policy(policy_name)
    filename = upload.filename or ""
    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    data = await upload.read()
    validate_file(policy, content_type=content_type, filename=filename, data=data)

    asset_id = snowflake_id(SnowflakeModule.MEDIA_ASSET)
    extension = filename.rsplit(".", 1)[-1].lower()
    now = utc_now()
    object_key = f"farm/{user.farm_id or 'global'}/{now:%Y/%m}/{asset_id}.{extension}"
    await get_storage().put(object_key, data, content_type=content_type)
    ttl_hours = policy.ttl_hours or settings.media_temp_ttl_hours
    asset = MediaAsset(
        id=asset_id,
        farm_id=user.farm_id,
        kind=policy_name,
        storage=settings.storage_backend,
        object_key=object_key,
        content_type=content_type,
        size_bytes=len(data),
        hash=hashlib.sha256(data).hexdigest(),
        status="temp",
        expires_at=now + timedelta(hours=ttl_hours),
        uploaded_by=user.id,
    )
    session.add(asset)
    await session.flush()
    return asset


async def upload_files(
    session: AsyncSession,
    user: AuthedUser,
    policy_name: str,
    uploads: Sequence[UploadSource],
) -> list[MediaUploadItemOut]:
    """逐文件上传：允许部分成功，失败项带业务码与说明。"""
    policy = get_policy(policy_name)
    if len(uploads) > policy.max_files:
        raise BizError(VALIDATION_ERROR, f"单次最多上传 {policy.max_files} 个文件")
    items: list[MediaUploadItemOut] = []
    for upload in uploads:
        try:
            asset = await _store_one(session, user, policy_name, upload)
        except BizError as exc:
            items.append(MediaUploadItemOut(error_code=exc.code, error_msg=exc.msg))
            continue
        items.append(MediaUploadItemOut(asset=await to_out(asset)))
    return items


__all__ = ["UploadSource", "build_url", "local_signature", "to_out", "upload_files"]
