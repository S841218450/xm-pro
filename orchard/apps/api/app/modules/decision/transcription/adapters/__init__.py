"""转写平台适配器：导入即注册；通用层不认识任何平台名。"""

from __future__ import annotations

from ..contract import register_adapter
from .bilibili import BilibiliTranscriptionAdapter


def ensure_builtin_adapters() -> None:
    """注册内置 adapter（幂等）：submit / worker 在解析平台前调用。"""
    register_adapter(BilibiliTranscriptionAdapter())


ensure_builtin_adapters()

__all__ = ["BilibiliTranscriptionAdapter", "ensure_builtin_adapters"]
