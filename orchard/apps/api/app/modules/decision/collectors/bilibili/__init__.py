"""B 站视频搜索采集器：导入即注册。"""

from ..registry import register, register_impl
from .collector import BilibiliSearchCollector
from .reply_collector import BilibiliReplyCollector
from .reply_spec import REPLY_SPEC
from .spec import SPEC

register(SPEC)
register_impl(BilibiliSearchCollector())
register(REPLY_SPEC)
register_impl(BilibiliReplyCollector())

__all__ = ["REPLY_SPEC", "SPEC"]
