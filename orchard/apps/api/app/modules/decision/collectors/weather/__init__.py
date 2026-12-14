"""气象灾害预警采集器：导入即注册规格与实现。"""

from ..registry import register, register_impl
from .collector import WeatherAlarmCollector
from .spec import SPEC

register(SPEC)
register_impl(WeatherAlarmCollector())

__all__ = ["SPEC"]
