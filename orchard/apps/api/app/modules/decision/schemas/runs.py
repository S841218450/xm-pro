"""执行记录 / 事件 / 原始行 / 过滤统计 / 文件资产 出入参。"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams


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
    # 运行中进度：pipeline 每页回写 stats，进行中也能看到抓取/新增计数
    stats: dict[str, Any] | None = None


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


class RunProgressOut(RunStatusOut):
    """C8 轻量进度：状态 + stats + after_seq 之后的新事件。"""

    events: list[EventOut] = Field(default_factory=list)
    last_seq: int = 0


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
    page_cursor: str
    pages_fetched: int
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
