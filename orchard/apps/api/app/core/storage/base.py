"""存储后端协议：本地卷与对象存储实现同一组异步读写接口。"""

from __future__ import annotations

from typing import Protocol


class Storage(Protocol):
    """对象存储最小面：写、读、删、签名 URL（不支持签名返回 None）。"""

    async def put(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def read(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...

    async def presigned_url(self, key: str, *, expires: int) -> str | None: ...
