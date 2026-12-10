"""广西涉农政务站群采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import GovCollector
from .spec import SPEC

register(SPEC)
register_impl(GovCollector())

__all__ = ["SPEC"]
