"""广西涉农政务站群采集器：导入即注册规格。"""

from ..registry import register
from .spec import SPEC

register(SPEC)

__all__ = ["SPEC"]
