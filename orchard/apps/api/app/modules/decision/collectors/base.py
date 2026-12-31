"""采集器能力声明与子任务校验。

分工（见[采集链路与 PG 队列](../../../../../docs/决策/2026-12-10-采集链路与PG队列.md)）：
- **代码侧**声明能力：采集方式、风险档、分页方式、支持的参数、可采字段；
- **库侧**只存用户选择（`params`/`fields`/`risk_override`）与 `spec_version`；
- 用户只能把风控**调保守**，不能调激进；关键词数量按采集器类型限额。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    COLLECT_FIELD_INVALID,
    COLLECT_PARAM_INVALID,
    COLLECT_RISK_TOO_AGGRESSIVE,
)
from app.core.http.exceptions import BizError


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class DedupeKind(StrEnum):
    URL = "url"  # 内容幂等：政策/资讯/论坛，按指纹进基底
    SAMPLE = "sample"  # 采样幂等：价格按时序入库，不做内容去重


class CollectorType(StrEnum):
    HTTP_LIST = "http_list"
    HTTP_SEARCH = "http_search"
    BROWSER_DETAIL = "browser_detail"


class PaginationKind(StrEnum):
    PAGE = "page"
    CURSOR = "cursor"
    NONE = "none"


class TargetKind(StrEnum):
    """业务基调：前端按它给采集器分组，意图与参数由它串联。

    取值口径见《采集任务创建流程重构》决策 §3.1；`knowledge` 为后续预留，暂无采集器。
    """

    PRODUCE_PRICE = "produce_price"
    AGRI_INPUT = "agri_input"
    POLICY = "policy"
    NEWS = "news"
    WEATHER = "weather"
    KNOWLEDGE = "knowledge"


TARGET_KIND_LABELS: dict[TargetKind, str] = {
    TargetKind.PRODUCE_PRICE: "产地价格",
    TargetKind.AGRI_INPUT: "农资行情",
    TargetKind.POLICY: "政策公告",
    TargetKind.NEWS: "前沿资讯",
    TargetKind.WEATHER: "气象预警",
    TargetKind.KNOWLEDGE: "农技知识",
}


class PacingProfile(BaseModel):
    """风险档对应的礼貌参数下限/上限（用户只能更保守）。"""

    key_pause_min_seconds: int
    key_pause_max_seconds: int
    page_pause_min_seconds: int
    page_pause_max_seconds: int
    daily_runs: int
    daily_items: int
    cooldown_minutes: int
    max_concurrency: int
    max_keywords: int


PACING: dict[RiskLevel, PacingProfile] = {
    RiskLevel.LOW: PacingProfile(
        key_pause_min_seconds=0,
        key_pause_max_seconds=2,
        page_pause_min_seconds=0,
        page_pause_max_seconds=1,
        daily_runs=24,
        daily_items=0,  # 0 = 不限
        cooldown_minutes=30,
        max_concurrency=2,
        max_keywords=10,
    ),
    RiskLevel.MEDIUM: PacingProfile(
        key_pause_min_seconds=15,
        key_pause_max_seconds=30,
        page_pause_min_seconds=2,
        page_pause_max_seconds=5,
        daily_runs=6,
        daily_items=500,
        cooldown_minutes=360,
        max_concurrency=1,
        max_keywords=10,
    ),
    RiskLevel.HIGH: PacingProfile(
        key_pause_min_seconds=120,
        key_pause_max_seconds=420,
        page_pause_min_seconds=5,
        page_pause_max_seconds=15,
        daily_runs=2,
        daily_items=200,
        cooldown_minutes=2880,
        max_concurrency=1,
        max_keywords=3,
    ),
}


class CollectorSpec(BaseModel):
    """采集器声明：新增平台 = 加一个 spec + 解析器，不改库结构。"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    code: str
    name: str
    # 业务基调（必填）：分组渲染与意图→参数构建都以此为准，前端不再硬编码分组
    target_kind: TargetKind
    collector_type: CollectorType
    risk_level: RiskLevel
    pagination_kind: PaginationKind
    params_schema: type[BaseModel]
    available_fields: list[str]
    required_fields: list[str]
    default_params: dict[str, object] = Field(default_factory=dict)
    parser_key: str
    # 两段式（列表→详情）：列表页只给标题+链接时，用该解析器再抓详情页取价格等字段
    detail_parser_key: str | None = None
    dedupe_kind: DedupeKind = DedupeKind.URL
    # 价格分类（仅 SAMPLE 去重类有意义）：produce/fertilizer/pesticide/index
    price_category: str = "produce"
    # 基底表的分类（政策/资讯/病虫情报）；价格类不进基底，这里仅作语义声明
    info_type: str = "news"
    notes: str = ""
    # 参数 UI 元数据：{字段: {"label": 中文标签, "description": 说明}}（C7，随能力清单下发）
    param_ui: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # 能力标签（C10）：需要浏览器通道 / 需要登录态凭证
    requires_browser: bool = False
    requires_credential: bool = False
    # C11 平台级 job 间隔（秒；0=不设，多平台同 worker 时启用）
    job_interval_seconds: int = 0
    # ASR 二期：采集后自动提交转写的平台键（None=不提交）；平台差异由 transcription adapter 提供
    transcription_platform: str | None = None
    # 单次 attempt 的墙钟上限（秒，0=不限）：按 execute_run 入口起算，含停顿
    timeout_seconds: int = 1800
    enabled: bool = True


class SubTaskConfig(BaseModel):
    """校验通过后的子任务配置（可直接落 `collect_subtask`）。"""

    collector_code: str
    collector_type: CollectorType
    risk_level: RiskLevel
    params: dict[str, object]
    fields: list[str]
    pacing: PacingProfile
    daily_item_cap: int
    spec_version: str


def pacing_for(spec: CollectorSpec) -> PacingProfile:
    return PACING[spec.risk_level]


def _validate_params(spec: CollectorSpec, params: dict[str, object]) -> dict[str, object]:
    try:
        parsed = spec.params_schema.model_validate(params)
    except ValidationError as exc:
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "(根)"
        raise BizError(
            COLLECT_PARAM_INVALID, f"采集参数不合法：{location} {first['msg']}"
        ) from exc
    return parsed.model_dump()


def _validate_fields(spec: CollectorSpec, fields: list[str]) -> list[str]:
    if not fields:
        raise BizError(COLLECT_FIELD_INVALID, "至少要选择一个采集字段")
    unknown = sorted(set(fields) - set(spec.available_fields))
    if unknown:
        raise BizError(COLLECT_FIELD_INVALID, f"该采集器不支持这些字段：{'、'.join(unknown)}")
    missing = sorted(set(spec.required_fields) - set(fields))
    if missing:
        raise BizError(
            COLLECT_FIELD_INVALID, f"缺少必需字段：{'、'.join(missing)}（否则无法入基底表）"
        )
    return fields


def _validate_risk_override(
    pacing: PacingProfile, override: dict[str, object] | None
) -> None:
    """只允许更保守：停顿调大、每日次数/条目调小。"""
    if not override:
        return
    floor_keys = ("key_pause_min_seconds", "page_pause_min_seconds", "daily_runs", "daily_items")
    for key, value in override.items():
        if key not in floor_keys:
            raise BizError(COLLECT_RISK_TOO_AGGRESSIVE, f"不支持覆盖该风控项：{key}")
        if not isinstance(value, int):
            raise BizError(COLLECT_RISK_TOO_AGGRESSIVE, f"风控项 {key} 必须是整数")
        base = getattr(pacing, key)
        more_conservative = value >= base if key.endswith("_seconds") else value <= base
        if not more_conservative:
            raise BizError(
                COLLECT_RISK_TOO_AGGRESSIVE,
                f"风控只能调保守：{key} 默认 {base}，不允许设为 {value}",
            )


def validate_subtask(
    *,
    collector_code: str,
    params: dict[str, object] | None,
    fields: list[str],
    keywords: list[str],
    risk_override: dict[str, object] | None = None,
    daily_item_cap: int | None = None,
) -> SubTaskConfig:
    """把用户输入校验成可落库的配置；不合法一律抛 BizError（20xx）。"""
    from .registry import get_collector

    spec = get_collector(collector_code)
    if spec is None or not spec.enabled:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在或已停用：{collector_code}")

    pacing = pacing_for(spec)
    validated_params = _validate_params(spec, params or spec.default_params)
    validated_fields = _validate_fields(spec, fields)
    _validate_risk_override(pacing, risk_override)

    # 列表型采集器：关键词只是入库前过滤，可留空表示"全量采集"（受每日条目上限约束）；
    # 搜索型/浏览器型必须有关键词，否则请求无从发起。
    if not keywords and spec.collector_type is not CollectorType.HTTP_LIST:
        raise BizError(COLLECT_PARAM_INVALID, "该采集器至少填一个关键词")
    if len(keywords) > pacing.max_keywords:
        raise BizError(
            COLLECT_PARAM_INVALID,
            f"{spec.name} 最多 {pacing.max_keywords} 个关键词（当前 {len(keywords)}）",
        )

    cap = daily_item_cap if daily_item_cap is not None else pacing.daily_items
    if pacing.daily_items and cap > pacing.daily_items:
        raise BizError(
            COLLECT_RISK_TOO_AGGRESSIVE,
            f"{spec.name} 每日条目上限不能超过 {pacing.daily_items}（当前 {cap}）",
        )

    return SubTaskConfig(
        collector_code=spec.code,
        collector_type=spec.collector_type,
        risk_level=spec.risk_level,
        params=validated_params,
        fields=validated_fields,
        pacing=pacing,
        daily_item_cap=cap,
        spec_version="1",
    )


@dataclass(frozen=True)
class FetchTarget:
    """一次抓取目标：公共流程按它发请求，采集器只负责"抓什么"。

    `cookies` 独立槽位、`sign` 是 fetch 前签名钩子（pipeline 与 probe 共用 prepare_target）；
    `headers` 覆盖默认 UA（UA 自洽的采集器自行给全），`body` 用于 POST。
    """

    url: str
    method: str = "GET"
    headers: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    cookies: dict[str, str] | None = None
    sign: Callable[[FetchTarget, Any], Awaitable[FetchTarget]] | None = None


class Collector(Protocol):
    """采集器实现契约（窄接口）。

    公共流程负责：run 生命周期、关键词顺序、限速停顿、重试退避、埋点、
    指纹、去重、过滤、统计；采集器只负责下列三件事。
    """

    spec: CollectorSpec

    async def build_targets(
        self, *, keyword: str, page_cursor: str, params: dict[str, Any]
    ) -> list[FetchTarget]:
        """给出「当前 page_cursor / 该关键词」要抓的 URL 列表。

        page_cursor 是不透明字符串：PAGE 型是页码（"1"/"2"…，自行 int() 回来用），
        CURSOR 型是平台游标原样。空串/首轮固定为 "1"。
        """
        ...

    def has_next(
        self, *, page_cursor: str, page_item_count: int, new_item_count: int
    ) -> bool:
        """本轮之后是否继续翻页（空页、重复率过高、到上限都由流程另行判断）。

        CURSOR 型的「下一页游标」不在这里算，见可选方法 next_cursor()。
        """
        ...


@dataclass(frozen=True)
class CursorDecision:
    """CURSOR 型 next_cursor 的返回：下一页游标（None 即终止）+ 终止原因。"""

    cursor: str | None = None
    terminated_by: str | None = None


class CursorCollector(Protocol):
    """CURSOR 型采集器需额外实现的钩子：从本页响应里取出下一页游标。

    可选：只有 spec.pagination_kind == CURSOR 的采集器需要实现（结构检查在运行时）。
    """

    def next_cursor(
        self, *, page_cursor: str, bodies: list[str]
    ) -> str | CursorDecision | None:
        """返回下一页游标；None/CursorDecision(None, 原因) 表示没有下一页。"""
        ...
