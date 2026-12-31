"""政策 / 资讯（基底表）出入参。"""

from datetime import datetime
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams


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
    transcript_state: str = "not_applicable"
    transcript_source: str | None = None
    transcript_model: str | None = None
    transcript_text: str | None = None
    transcript_at: datetime | None = None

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


class InfoTranscribeIn(BaseModel):
    """管理入口手动提交转写（request 仍过白名单）。"""

    mode: str = "subtitle_then_asr"
    platform: str | None = None
    request: dict[str, Any] = Field(default_factory=dict)


class SubmitReceiptOut(BaseModel):
    status: str
    job_id: str = ""
    action: str = ""
    error: str = ""
    retryable: bool = False
