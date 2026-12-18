"""本地卷存储：路径锚定 asset_dir，读写前校验不越界。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.core.files import asset_root


def _resolve(key: str) -> Path:
    root = asset_root().resolve()
    target = (root / key).resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"媒体路径越界：{key}")
    return target


class LocalStorage:
    """本地卷实现：适合单机部署；访问 URL 由 media 路由签名直出。"""

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        target = _resolve(key)

        def _write() -> None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

        await asyncio.to_thread(_write)

    async def read(self, key: str) -> bytes:
        target = _resolve(key)
        return await asyncio.to_thread(target.read_bytes)

    async def delete(self, key: str) -> None:
        target = _resolve(key)

        def _delete() -> None:
            if target.is_file():
                target.unlink()

        await asyncio.to_thread(_delete)

    async def presigned_url(self, key: str, *, expires: int) -> str | None:
        return None
