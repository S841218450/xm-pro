"""media 出入参：上传逐文件结果 + 资产视图（URL 为短期签名，不落库）。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MediaAssetOut(BaseModel):
    """媒体视图：url 为未过期签名地址，私有桶重新获取即可。"""

    id: str
    kind: str
    content_type: str
    size_bytes: int
    url: str
    status: str
    ref_type: str | None = None
    ref_id: str | None = None
    expires_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MediaUploadItemOut(BaseModel):
    """单个文件结果：成功给 asset，失败给 code/msg，批量允许部分成功。"""

    asset: MediaAssetOut | None = None
    error_code: int | None = None
    error_msg: str | None = None


class MediaUploadOut(BaseModel):
    items: list[MediaUploadItemOut]
