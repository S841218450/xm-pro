"""采集器能力下发（静态清单，非业务分页）。"""

from __future__ import annotations

from ..collectors import list_collectors, target_kind_options
from ..schemas import CollectorOut, TargetKindOut
from ._common import collector_out


def list_collectors_out() -> list[CollectorOut]:
    return [collector_out(spec) for spec in list_collectors()]


def list_target_kinds_out() -> list[TargetKindOut]:
    """业务基调选项：前端按它分组渲染（取代硬编码 TARGET_OPTIONS）。"""
    return [TargetKindOut(value=value, label=label) for value, label in target_kind_options()]
