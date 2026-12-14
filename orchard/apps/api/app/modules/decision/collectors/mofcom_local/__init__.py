"""地方监测采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import MofcomLocalCollector
from .spec import SPEC

register(SPEC)
register_impl(MofcomLocalCollector())

__all__ = ["SPEC"]
