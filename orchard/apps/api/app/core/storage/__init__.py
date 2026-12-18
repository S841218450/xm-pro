"""存储后端工厂：按配置返回本地卷或 COS；清理任务按资产自身后端取实例。"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import settings

from .base import Storage
from .cos import CosStorage
from .local import LocalStorage

_local = LocalStorage()


@lru_cache
def _cos() -> CosStorage:
    return CosStorage()


def get_storage(backend: str | None = None) -> Storage:
    """取存储实例：默认按 settings.storage_backend，指定 backend 用于历史资产。"""
    name = backend or settings.storage_backend
    if name == "cos":
        return _cos()
    return _local


__all__ = ["Storage", "get_storage"]
