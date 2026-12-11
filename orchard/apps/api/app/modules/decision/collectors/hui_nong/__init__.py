"""惠农网产地行情采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import HuiNongCollector
from .spec import SPEC

register(SPEC)
register_impl(HuiNongCollector())

__all__ = ["SPEC"]
