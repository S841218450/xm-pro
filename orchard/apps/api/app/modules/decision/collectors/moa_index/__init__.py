"""200 指数采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import MoaIndexCollector
from .spec import SPEC

register(SPEC)
register_impl(MoaIndexCollector())

__all__ = ["SPEC"]
