"""农业农村部政策法规采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import MoaGovCollector
from .spec import SPEC

register(SPEC)
register_impl(MoaGovCollector())

__all__ = ["SPEC"]
