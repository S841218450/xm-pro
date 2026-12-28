"""过滤规则（用户配置）与试匹配出入参。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams

# 规则词表：参数化匹配（内置噪音/短内容/时间异常在代码层 filters.py）
RuleCode = Literal["keyword_exclude", "keyword_include"]


class FilterRuleIn(BaseModel):
    """新建/更新规则：words 落 `params.words`。"""

    name: str = Field(min_length=1, max_length=64)
    rule_code: RuleCode = "keyword_exclude"
    words: list[str] = Field(min_length=1, max_length=50)
    enabled: bool = True


class FilterRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    words: list[str] | None = Field(default=None, min_length=1, max_length=50)
    enabled: bool | None = None


class FilterRuleOut(BaseModel):
    id: str
    name: str
    rule_code: str
    # guard: allow-API-003 关键词是规则表格的展示列（≤50 词），随行返回免二次拉详情
    words: list[str] = Field(default_factory=list)
    enabled: bool
    version: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FilterRuleQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)
    rule_code: str | None = Field(default=None, max_length=32)
    enabled: bool | None = None


class RuleTestIn(BaseModel):
    """试匹配：粘贴标题/摘要即时判定（不落库、不回源）。"""

    title: str = Field(min_length=1, max_length=300)
    summary: str | None = Field(default=None, max_length=2000)


class RuleTestHitOut(BaseModel):
    tag: str
    message: str


class RuleTestOut(BaseModel):
    filtered: bool
    tag: str | None = None
    message: str | None = None
    hits: list[RuleTestHitOut] = Field(default_factory=list)
