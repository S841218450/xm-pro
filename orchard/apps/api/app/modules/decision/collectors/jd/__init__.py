"""京东商品详情（浏览器兜底）采集器：导入即注册规格。"""

from ..registry import register
from .spec import SPEC

register(SPEC)

__all__ = ["SPEC"]
