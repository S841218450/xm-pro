"""统一信封响应模型（response_model=Envelope[XxxOut] 用）。"""

from typing import Generic, TypeVar

from app.core.exceptions import Envelope

T = TypeVar("T")


class EnvelopeOut(Envelope[Generic[T]]):  # type: ignore[valid-type]
    """OpenAPI 文档承载用；运行时直接用 Envelope。"""
