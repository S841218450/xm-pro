"""气象灾害预警（P2，默认停用）采集器：导入即注册规格。"""

from ..registry import register
from .spec import SPEC

register(SPEC)

__all__ = ["SPEC"]
