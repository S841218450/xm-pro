"""采集器能力下发（静态清单，非业务分页）。"""

from __future__ import annotations

from ..collectors import list_collectors
from ..schemas import CollectorOut
from ._common import collector_out


def list_collectors_out() -> list[CollectorOut]:
    return [collector_out(spec) for spec in list_collectors()]
