"""采集计划 / 采集器能力 / 意图换参 / 试采 出入参。"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams

PlanMode = Literal["continuous", "backfill"]
# 业务基调（与 collectors/base.py TargetKind 一一对应）
TargetKindLiteral = Literal[
    "produce_price", "agri_input", "policy", "news", "weather", "knowledge"
]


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


class TargetKindOut(BaseModel):
    """业务基调选项：前端按它分组渲染采集器（不再硬编码分组与 code 清单）。"""

    value: str
    label: str


class CollectorOut(BaseModel):
    """采集器能力下发：前端据此渲染表单与勾选项。"""

    code: str
    name: str
    target_kind: str
    target_kind_label: str
    collector_type: str
    risk_level: str
    pagination_kind: str
    dedupe_kind: str
    available_fields: list[str]
    required_fields: list[str]
    default_params: dict[str, Any]
    params_schema: dict[str, Any]
    param_ui: dict[str, Any] = Field(default_factory=dict)
    requires_browser: bool = False
    requires_credential: bool = False
    job_interval_seconds: int = 0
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
    # 意图结构化落库（可空，兼容存量计划）：业务基调 + 结构化意图原值
    target_kind: TargetKindLiteral | None = None
    target_intent: dict[str, Any] | None = None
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
    target_kind: TargetKindLiteral | None = None
    target_intent: dict[str, Any] | None = None
    subtasks: list[SubTaskIn] | None = None


class PlanOut(BaseModel):
    """列表出参：只给表格列 + 主键（接口规范 §3.4，禁止冗余字段）。"""

    id: str
    name: str
    mode: str
    enabled: bool
    target_kind: str | None = None
    window_from: str
    window_to: str
    subtask_count: int = 0
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlanDetailOut(PlanOut):
    """明细出参：详情/编辑才需要全量业务字段。"""

    interval_seconds: int
    retry_cap: int
    skip_probability: int
    remark: str | None = None
    target_intent: dict[str, Any] | None = None
    created_at: datetime
    subtasks: list[SubTaskOut] = Field(default_factory=list)


class PlanQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None


class TriggerResultOut(BaseModel):
    run_ids: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)


class ParamDraftIn(BaseModel):
    """意图换参数草稿：传 Step1 产出的结构化意图原值。"""

    target_intent: dict[str, Any] = Field(default_factory=dict)


class ParamDraftOut(BaseModel):
    """参数草稿：前端与默认参数合并后再微调；manual_hint 非空表示需人工补充。"""

    collector_code: str
    params: dict[str, Any] = Field(default_factory=dict)
    keywords: list[str] = Field(default_factory=list)
    note: str | None = None
    manual_hint: str | None = None
    has_builder: bool = False


class ProbeIn(BaseModel):
    """试采入参：单页、限 10 条、不补详情、不落库、不写业务表。"""

    params: dict[str, Any] | None = None
    keywords: list[str] = Field(default_factory=list, max_length=20)
    fields: list[str] = Field(default_factory=list)


class ProbeItemOut(BaseModel):
    title: str
    source_url: str
    summary: str | None = None
    published_at: datetime | None = None
    matched: bool = True
    extra: dict[str, Any] = Field(default_factory=dict)


class ProbeOut(BaseModel):
    collector_code: str
    target_url: str | None = None
    parsed: int = 0
    returned: int = 0
    truncated: bool = False
    elapsed_ms: int = 0
    items: list[ProbeItemOut] = Field(default_factory=list)
    note: str | None = None
