"""中国农科院要闻采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import CaasNewsCollector
from .spec import SPEC

register(SPEC)
register_impl(CaasNewsCollector())

__all__ = ["SPEC"]
