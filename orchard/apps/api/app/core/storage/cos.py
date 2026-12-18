"""腾讯云 COS 私有桶存储：SDK 仅在 cos 模式按需导入。"""

from __future__ import annotations

import asyncio
from typing import Any

from app.core.config import settings


class CosStorage:
    """私有桶实现：DB 只存 object_key，访问经预签名 URL。"""

    def __init__(self) -> None:
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            from qcloud_cos import CosConfig, CosS3Client

            if not (settings.cos_region and settings.cos_bucket):
                raise RuntimeError("COS 未配置：COS_REGION / COS_BUCKET 不能为空")
            config = CosConfig(
                Region=settings.cos_region,
                SecretId=settings.cos_secret_id,
                SecretKey=settings.cos_secret_key,
                Scheme="https",
            )
            self._client = CosS3Client(config)
        return self._client

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        def _put() -> None:
            self._get_client().put_object(
                Bucket=settings.cos_bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )

        await asyncio.to_thread(_put)

    async def read(self, key: str) -> bytes:
        def _read() -> bytes:
            resp = self._get_client().get_object(Bucket=settings.cos_bucket, Key=key)
            return bytes(resp["Body"].get_raw_stream().read())

        return await asyncio.to_thread(_read)

    async def delete(self, key: str) -> None:
        def _delete() -> None:
            self._get_client().delete_object(Bucket=settings.cos_bucket, Key=key)

        await asyncio.to_thread(_delete)

    async def presigned_url(self, key: str, *, expires: int) -> str | None:
        def _sign() -> str:
            return str(
                self._get_client().get_presigned_url(
                    Method="GET",
                    Bucket=settings.cos_bucket,
                    Key=key,
                    Expired=expires,
                )
            )

        return await asyncio.to_thread(_sign)
