"""批发市场价格信息（仅元数据）采集器：导入即注册规格。"""

from ..registry import register
from .spec import SPEC

register(SPEC)

__all__ = ["SPEC"]
