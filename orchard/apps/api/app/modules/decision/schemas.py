"""采集模块出入参：计划/子任务/采集器能力/执行记录/资讯/价格/监控。"""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams

PlanMode = Literal["continuous", "backfill"]
# 价格分类（与 models.PRICE_CATEGORIES 对应）：produce 产地价 / fertilizer 化肥 /
# pesticide 农药 / index 指数（如农业农村部 200 指数，`price` 存指数点位）
PriceCategory = Literal["produce", "fertilizer", "pesticide", "index"]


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
    """列表出参：只给表格列 + 主键（接口规范 §3.4，禁止冗余字段）。"""

    id: str
    name: str
    mode: str
    enabled: bool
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
    created_at: datetime
    subtasks: list[SubTaskOut] = Field(default_factory=list)


class PlanQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None


class RunOut(BaseModel):
    """执行记录列表出参：只给列表列。

    `stats` 留在列表是因为列表里就有「抓取/新增/落库」摘要列（前端真实消费）；
    `type`/`subtask_id`/`started_at` 只在详情用，不进列表。
    """

    id: str
    status: str
    scope_key: str | None = None
    attempts: int
    error: str | None = None
    stats: dict[str, Any] | None = None
    created_at: datetime
    finished_at: datetime | None = None


class RunStatusOut(BaseModel):
    """单个执行的状态轮询出参（不含 id，路径已带）。"""

    status: str
    attempts: int
    finished_at: datetime | None = None


class RunStatusItemOut(RunStatusOut):
    """批量轮询项：带上 id 用于前端按行合并，字段仍只有状态类。"""

    id: str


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
    """执行详情：明细字段 + 事件时间线。"""

    type: str
    subtask_id: str | None = None
    started_at: datetime | None = None
    events: list[EventOut] = Field(default_factory=list)


class KeywordOut(BaseModel):
    """run 内关键词进度（列表型采集器只有一行伪关键词 `*`）。"""

    id: str
    keyword: str
    seq: int
    status: str
    attempts: int
    page_cursor: int
    fetched_count: int

    model_config = ConfigDict(from_attributes=True)


class RawQuery(PageParams):
    """执行原始行的筛选（filtered=true 只看被规则挡掉的）。"""

    filtered: bool | None = None


class RawItemOut(BaseModel):
    """原始行列表：只给排查用列，完整 payload 走详情。"""

    id: str
    title: str | None = None
    source_url: str
    fingerprint: str
    filtered_by: str | None = None
    fetched_at: datetime


class RawDetailOut(RawItemOut):
    run_id: str
    keyword_id: str | None = None
    subtask_id: str
    fingerprint_algo: str
    payload: dict[str, Any] = Field(default_factory=dict)


class FilterRuleCountOut(BaseModel):
    tag: str
    count: int


class FilterStatsOut(BaseModel):
    total: int
    filtered: int
    passed: int
    by_rule: list[FilterRuleCountOut] = Field(default_factory=list)


class FileAssetOut(BaseModel):
    """失败快照等文件资产：路径不外泄，只给元数据与文本预览。"""

    id: str
    kind: str
    content_type: str
    size_bytes: int
    created_at: datetime
    preview: str | None = None


class InfoOut(BaseModel):
    """政策/资讯列表项（基底表投影，不含 raw/指纹等内部字段）。"""

    id: str
    info_type: str
    title: str
    summary: str | None = None
    source_url: str
    author: str | None = None
    published_at: datetime | None = None
    is_read: bool
    first_seen_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InfoQuery(PageParams):
    info_type: str | None = Field(default=None, max_length=20)
    keyword: str | None = Field(default=None, max_length=64)
    unread_only: bool = False
    days: int = Field(default=90, ge=1, le=3650)


class InfoIn(BaseModel):
    """人工录入政策/资讯：写入基底表，与采集来的条目同表展示。"""

    info_type: Literal["policy", "news", "alarm", "research"]
    title: str = Field(min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    source_url: str = Field(default="", max_length=500)
    author: str | None = Field(default=None, max_length=128)
    published_at: AwareDatetime | None = None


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
    category: str
    regions: list[str] = Field(default_factory=list)
    samples: int
    latest_price: str
    latest_at: datetime
    unit: str


class PriceQuery(PageParams):
    variety: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    # 价格分类：不传则跨分类（兼容旧调用），前端按页签传 produce/fertilizer/pesticide
    category: PriceCategory | None = None
    days: int = Field(default=90, ge=1, le=3650)


class PriceManualIn(BaseModel):
    """人工录入一条价格（source 固定 manual，同一采样时刻幂等）。

    农资本地零售没有公开源，靠这里录；`spec`/`store` 先落 `raw` JSON，
    待字段稳定后再列化（调研 2026-12-11 §3.6）。
    """

    category: PriceCategory = "produce"
    variety: str = Field(min_length=1, max_length=64)
    region: str = Field(min_length=1, max_length=64)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    unit: str = Field(default="元/斤", min_length=1, max_length=16)
    sample_at: AwareDatetime
    source_url: str = Field(default="", max_length=500)
    spec: str | None = Field(default=None, max_length=64, description="包装/含量，如 50kg/袋")
    store: str | None = Field(default=None, max_length=64, description="经销商/门店")


class PriceSnapshotOut(BaseModel):
    id: str
    source: str
    category: str
    region: str
    variety: str
    price: str  # Decimal 序列化为字符串，避免前端浮点丢精度
    unit: str
    sample_at: datetime


class MonitorTodayOut(BaseModel):
    runs: int = 0
    succeeded: int = 0
    failed: int = 0
    running: int = 0


class MonitorWeekOut(BaseModel):
    runs: int = 0
    succeeded: int = 0


class MonitorCooldownOut(BaseModel):
    collector_code: str
    seconds_left: int


class MonitorChannelOut(BaseModel):
    collector_code: str
    name: str
    risk_level: str
    enabled: bool
    available: bool = True
    last_status: str | None = None
    last_run_at: datetime | None = None


class MonitorOverviewOut(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list)
    today: MonitorTodayOut = Field(default_factory=MonitorTodayOut)
    week: MonitorWeekOut = Field(default_factory=MonitorWeekOut)
    cooldowns: list[MonitorCooldownOut] = Field(default_factory=list)
    channels: list[MonitorChannelOut] = Field(default_factory=list)


class CollectSwitchIn(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list, max_length=20)


class CollectSwitchOut(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None


class TriggerResultOut(BaseModel):
    run_ids: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
