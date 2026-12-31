"""B 站视频搜索采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import BilibiliSearchCollector
from .spec import SPEC

register(SPEC)
register_impl(BilibiliSearchCollector())

__all__ = ["SPEC"]
