"""采集工作台（清洗漏斗 + 告警列表）出入参。"""

from datetime import datetime

from pydantic import BaseModel, Field


class FunnelLayerOut(BaseModel):
    """漏斗一层：count = 到达该层的条数；drop_* = 从上一层到本层的流失构成。"""

    key: str
    label: str
    count: int
    drop_filtered: int = 0
    drop_duplicated: int = 0


class FunnelOut(BaseModel):
    window_days: int
    runs: int = 0
    layers: list[FunnelLayerOut] = Field(default_factory=list)


class AlertOut(BaseModel):
    """告警项：冷却 / 熔断 / 空结果 / 失败轮次。"""

    level: str  # alert | warn | info
    kind: str  # cooldown | blocked | circuit_open | empty_result | failed
    collector_code: str | None = None
    title: str
    message: str
    run_id: str | None = None
    occurred_at: datetime | None = None


class WorkbenchAlertsOut(BaseModel):
    items: list[AlertOut] = Field(default_factory=list)
