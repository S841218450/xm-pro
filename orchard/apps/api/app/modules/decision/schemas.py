"""采集模块出入参：计划/子任务/采集器能力/执行记录。"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import PageParams

PlanMode = Literal["continuous", "backfill"]


class PacingOut(BaseModel):
    key_pause_min_seconds: int
    key_pause_max_seconds: int
    page_pause_min_seconds: int
    page_pause_max_seconds: int
    daily_runs: int
    daily_items: int
    cooldown_minutes: int
    max_concurrency: int
    max_keywords: int


class CollectorOut(BaseModel):
    """采集器能力下发：前端据此渲染表单与勾选项。"""

    code: str
    name: str
    collector_type: str
    risk_level: str
    pagination_kind: str
    dedupe_kind: str
    available_fields: list[str]
    required_fields: list[str]
    default_params: dict[str, Any]
    params_schema: dict[str, Any]
    pacing: PacingOut
    enabled: bool
    notes: str


class SubTaskIn(BaseModel):
    collector_code: str = Field(max_length=32)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    params: dict[str, Any] = Field(default_factory=dict)
    fields: list[str] = Field(default_factory=list)
    risk_override: dict[str, Any] | None = None
    daily_item_cap: int | None = Field(default=None, ge=0)
    max_pages_per_keyword: int = Field(default=10, ge=1, le=50)


class SubTaskOut(BaseModel):
    id: str
    collector_code: str
    collector_name: str
    collector_type: str
    risk_level: str
    enabled: bool
    keywords: list[str]
    params: dict[str, Any]
    fields: list[str]
    page_size: int
    max_pages_per_keyword: int
    daily_item_cap: int
    watermark_from: datetime | None = None
    watermark_to: datetime | None = None


class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    mode: PlanMode = "continuous"
    interval_seconds: int = Field(default=86400, ge=300)
    retry_cap: int = Field(default=3, ge=1, le=10)
    window_from: str = Field(default="04:00", pattern=r"^\d{2}:\d{2}$")
    window_to: str = Field(default="07:00", pattern=r"^\d{2}:\d{2}$")
    skip_probability: int = Field(default=0, ge=0, le=100)
    remark: str | None = Field(default=None, max_length=255)
    subtasks: list[SubTaskIn] = Field(min_length=1)


class PlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    mode: PlanMode | None = None
    interval_seconds: int | None = Field(default=None, ge=300)
    retry_cap: int | None = Field(default=None, ge=1, le=10)
    window_from: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    window_to: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    skip_probability: int | None = Field(default=None, ge=0, le=100)
    remark: str | None = Field(default=None, max_length=255)
    subtasks: list[SubTaskIn] | None = None


class PlanOut(BaseModel):
    id: str
    name: str
    mode: str
    enabled: bool
    interval_seconds: int
    retry_cap: int
    window_from: str
    window_to: str
    skip_probability: int
    remark: str | None = None
    subtask_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlanDetailOut(PlanOut):
    subtasks: list[SubTaskOut] = Field(default_factory=list)


class PlanQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None


class RunOut(BaseModel):
    id: str
    type: str
    status: str
    scope_key: str | None = None
    attempts: int
    subtask_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    stats: dict[str, Any] | None = None
    created_at: datetime


class RunQuery(PageParams):
    plan_id: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=20)


class EventOut(BaseModel):
    seq: int
    stage: str
    level: str
    message: str
    payload: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RunDetailOut(RunOut):
    events: list[EventOut] = Field(default_factory=list)


class PricePointOut(BaseModel):
    sample_at: datetime
    price: str  # Decimal 序列化为字符串，避免前端浮点丢精度
    unit: str


class PriceSummaryOut(BaseModel):
    count: int
    first_price: str | None = None
    latest_price: str | None = None
    min_price: str | None = None
    max_price: str | None = None
    change_pct: float | None = None


class PriceSeriesOut(BaseModel):
    variety: str
    region: str | None = None
    unit: str | None = None
    points: list[PricePointOut] = Field(default_factory=list)
    summary: PriceSummaryOut


class PriceVarietyOut(BaseModel):
    variety: str
    regions: list[str] = Field(default_factory=list)
    samples: int
    latest_price: str
    latest_at: datetime
    unit: str


class PriceQuery(PageParams):
    variety: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    days: int = Field(default=90, ge=1, le=3650)


class TriggerResultOut(BaseModel):
    run_ids: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
