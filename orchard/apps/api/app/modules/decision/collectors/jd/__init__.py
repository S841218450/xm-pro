"""京东商品详情（浏览器兜底）采集器：导入即注册规格。"""

from ..registry import register, register_impl
from .collector import JdDetailCollector
from .spec import SPEC

register(SPEC)
register_impl(JdDetailCollector())

__all__ = ["SPEC"]
