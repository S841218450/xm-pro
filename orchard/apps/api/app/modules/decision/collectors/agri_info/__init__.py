"""中国农业农村信息网采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import AgriInfoCollector
from .spec import SPEC

register(SPEC)
register_impl(AgriInfoCollector())

__all__ = ["SPEC"]
