"""统计局旬报采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import StatsAgriCollector
from .spec import SPEC

register(SPEC)
register_impl(StatsAgriCollector())

__all__ = ["SPEC"]
