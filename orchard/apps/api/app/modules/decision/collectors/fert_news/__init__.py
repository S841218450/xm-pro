"""中肥网资讯采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import FertNewsCollector
from .spec import SPEC

register(SPEC)
register_impl(FertNewsCollector())

__all__ = ["SPEC"]
