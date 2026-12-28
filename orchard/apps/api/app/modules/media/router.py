"""media 路由：上传、元数据、本地签名直出、删除临时媒体。"""

from typing import Annotated

from fastapi import Depends, File, Form, UploadFile
from fastapi.responses import Response

from app.core.http.response import Envelope, ok
from app.core.http.routing import make_router
from app.core.permissions import MEDIA_UPLOAD
from app.db.session import SessionDep
from app.modules.auth.deps import AuthedUser, CurrentUser, require_permission

from . import service
from .schemas import MediaAssetOut, MediaUploadOut

router = make_router(prefix="/media", tags=["media"])

CanUpload = Annotated[AuthedUser, Depends(require_permission(MEDIA_UPLOAD))]


@router.post("/upload", response_model=Envelope[MediaUploadOut], summary="批量上传媒体")
async def upload_media(
    session: SessionDep,
    user: CanUpload,
    policy: Annotated[str, Form(description="上传用途：task_photo 等")],
    files: Annotated[list[UploadFile], File(description="一个或多个文件")],
) -> Envelope[MediaUploadOut]:
    items = await service.upload_files(session, user, policy, files)
    return ok(MediaUploadOut(items=items), msg="已上传")


@router.get("/{asset_id}", response_model=Envelope[MediaAssetOut], summary="媒体元数据")
async def get_media(
    asset_id: str, session: SessionDep, user: CurrentUser
) -> Envelope[MediaAssetOut]:
    asset = await service.get_asset_or_scope(session, user, asset_id)
    return ok(await service.to_out(asset))


@router.get("/{asset_id}/raw", summary="本地媒体签名直出")
# guard: allow-API-001 二进制媒体直出，不套 JSON 信封
async def get_media_raw(
    asset_id: str, sig: str, exp: int, session: SessionDep
) -> Response:
    asset = await service.get_local_asset(session, asset_id)
    service.verify_raw_signature(asset.id, exp, sig)
    data = await service.read_raw(asset)
    return Response(
        content=data,
        media_type=asset.content_type,
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.delete("/{asset_id}", response_model=Envelope[None], summary="删除临时媒体")
async def delete_media(
    asset_id: str, session: SessionDep, user: CanUpload
) -> Envelope[None]:
    await service.delete_asset(session, user, asset_id)
    return ok(None, msg="已删除")
