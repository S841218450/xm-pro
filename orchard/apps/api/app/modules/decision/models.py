"""采集域 ORM：计划 → 子任务 → 关键词 → 原始行 → 基底 → 过滤规则。

口径：[采集链路与 PG 队列](../../../../docs/决策/2026-12-10-采集链路与PG队列.md)。
- run 由 `job_run(type='collect')` 承载，本文件不建 run 表；
- 价格不做内容去重（按时序入 `goods_price_snapshot`）；
- 政策/资讯/论坛按指纹去重进 `collect_base_item`，手动录入同表（`subtask_id='manual'`）。
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

from .transcription.states import TRANSCRIPT_NOT_APPLICABLE

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")

# 计划模式
PLAN_CONTINUOUS = "continuous"  # 持续跟进：定时增量，从上一轮最早时间点重叠重扫
PLAN_BACKFILL = "backfill"  # 周期补全：一次性补漏，完成或达重试上限即终态

# 人工录入的基底行没有真实子任务：用保留 id 占位，使 (subtask_id, fingerprint)
# 唯一约束同样挡重复录入；采集链路查询不按 subtask 过滤，两者在页面同表展示。
MANUAL_SUBTASK_ID = "manual"
# 人工录入价格的来源标识（唯一键含 source，不与采集来源混淆）。
MANUAL_PRICE_SOURCE = "manual"

# 价格分类：产地价与农资价进同一张时序表，靠 category 分区
# （若不分，化肥均价会和产地挂牌价混进同一条趋势线）。
PRICE_CATEGORY_PRODUCE = "produce"
PRICE_CATEGORY_FERTILIZER = "fertilizer"
PRICE_CATEGORY_PESTICIDE = "pesticide"
PRICE_CATEGORY_INDEX = "index"
PRICE_CATEGORIES = (
    PRICE_CATEGORY_PRODUCE,
    PRICE_CATEGORY_FERTILIZER,
    PRICE_CATEGORY_PESTICIDE,
    PRICE_CATEGORY_INDEX,
)


class CollectPlan(Base, IdTimestampMixin):
    """采集计划：采集器集 + 关键词集 + 模式 + 过滤规则。"""

    __tablename__ = "collect_plan"
    __snowflake_module__ = SnowflakeModule.COLLECT_PLAN

    name: Mapped[str] = mapped_column(String(64), index=True)
    mode: Mapped[str] = mapped_column(String(20), default=PLAN_CONTINUOUS)
    enabled: Mapped[bool] = mapped_column(default=True)
    interval_seconds: Mapped[int] = mapped_column(Integer, default=24 * 3600)
    retry_cap: Mapped[int] = mapped_column(Integer, default=3)
    # 采集窗口（本地时区 HH:MM），scheduler 在窗口内随机时刻入队
    window_from: Mapped[str] = mapped_column(String(5), default="04:00")
    window_to: Mapped[str] = mapped_column(String(5), default="07:00")
    skip_probability: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    filter_rule_id: Mapped[str | None] = mapped_column(String(32))
    remark: Mapped[str | None] = mapped_column(String(255))
    # 意图结构化落库（决策 2026-12-22 §3.1）：业务基调 + 结构化意图原值；
    # 存量计划不回填（可空），表单回显与后续 MCP 任务草稿复用
    target_kind: Mapped[str | None] = mapped_column(String(32))
    target_intent: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)


class CollectSubtask(Base, IdTimestampMixin):
    """计划 × 采集器：风控与并发单位（`collector_code` 即 job_run.scope_key）。"""

    __tablename__ = "collect_subtask"
    __snowflake_module__ = SnowflakeModule.COLLECT_SUBTASK

    plan_id: Mapped[str] = mapped_column(ForeignKey("collect_plan.id"), index=True)
    collector_code: Mapped[str] = mapped_column(String(32), index=True)
    collector_type: Mapped[str] = mapped_column(String(20))
    risk_level: Mapped[str] = mapped_column(String(10))
    enabled: Mapped[bool] = mapped_column(default=True)

    keywords: Mapped[list[str]] = mapped_column(JSON_VARIANT, default=list)
    params: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, default=dict)
    fields: Mapped[list[str]] = mapped_column(JSON_VARIANT, default=list)
    spec_version: Mapped[str] = mapped_column(String(16), default="1")
    # 风控覆盖：只允许比档位更保守（见 collectors/base.py 校验）
    risk_override: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)

    page_size: Mapped[int] = mapped_column(Integer, default=20)
    max_pages_per_keyword: Mapped[int] = mapped_column(Integer, default=10)
    stop_on_repeat_ratio: Mapped[int] = mapped_column(Integer, default=80)  # 连续重复占比阈值 %
    daily_item_cap: Mapped[int] = mapped_column(Integer, default=500)

    # 水位：上一轮覆盖到的最早/最晚发布时间（continuous 从 from 往前重叠重扫）
    watermark_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    watermark_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 软删：子任务有执行历史（collect_keyword 外键）时不能硬删，
    # 改配置走「旧行软删 + 新行插入」，唯一性用部分索引只约束未删行。
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index(
            "uq_collect_subtask_plan_collector",
            "plan_id",
            "collector_code",
            unique=True,
            postgresql_where=deleted_at.is_(None),
        ),
    )


class CollectKeyword(Base, IdTimestampMixin):
    """run 内的关键词步骤：顺序执行、可断点续跑（分页游标）。"""

    __tablename__ = "collect_keyword"
    __snowflake_module__ = SnowflakeModule.COLLECT_KEYWORD

    run_id: Mapped[str] = mapped_column(ForeignKey("job_run.id"), index=True)
    subtask_id: Mapped[str] = mapped_column(ForeignKey("collect_subtask.id"), index=True)
    keyword: Mapped[str] = mapped_column(String(64))
    seq: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    # 不透明游标：PAGE 型是页码字符串（"1"/"2"…），CURSOR 型是平台游标原样
    page_cursor: Mapped[str] = mapped_column(Text, default="1")
    # 已抓页数：max_pages 与展示都以它为准（游标不透明，不能再比大小/自增）
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0)
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (Index("ix_collect_keyword_run_seq", "run_id", "seq"),)


class CollectRawItem(Base, IdTimestampMixin):
    """原始抽取行：原样保留（90 天），供重跑解析、排查与规则调参。"""

    __tablename__ = "collect_raw_item"
    __snowflake_module__ = SnowflakeModule.COLLECT_RAW_ITEM

    run_id: Mapped[str] = mapped_column(ForeignKey("job_run.id"), index=True)
    keyword_id: Mapped[str | None] = mapped_column(String(32), index=True)
    subtask_id: Mapped[str] = mapped_column(String(32), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, default=dict)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    fingerprint_algo: Mapped[str] = mapped_column(String(32), default="v1")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    filtered_by: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (Index("ix_collect_raw_item_sub_fp", "subtask_id", "fingerprint"),)


class CollectBaseItem(Base, IdTimestampMixin):
    """基底：指纹去重后的当前态（政策/资讯/论坛）。价格不入此表。"""

    __tablename__ = "collect_base_item"
    __snowflake_module__ = SnowflakeModule.COLLECT_BASE_ITEM

    subtask_id: Mapped[str] = mapped_column(String(32), index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    info_type: Mapped[str] = mapped_column(String(20), default="news", index=True)
    is_read: Mapped[bool] = mapped_column(default=False)
    title: Mapped[str] = mapped_column(Text)
    author: Mapped[str | None] = mapped_column(String(128))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    summary: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    # ASR 二期最小转写字段（voc 12-28 S1.5 的 xm-pro 等价物）
    transcript_state: Mapped[str] = mapped_column(
        String(16),
        default=TRANSCRIPT_NOT_APPLICABLE,
        server_default=TRANSCRIPT_NOT_APPLICABLE,
        index=True,
    )
    transcript_source: Mapped[str | None] = mapped_column(String(16))
    transcript_model: Mapped[str | None] = mapped_column(String(64))
    transcript_text: Mapped[str | None] = mapped_column(Text)
    transcript_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        # 跨任务防重：指纹全局唯一（不再按 subtask_id 隔离）
        UniqueConstraint("fingerprint", name="uq_collect_base_item_fingerprint"),
        Index("ix_collect_base_item_type_pub", "info_type", "published_at"),
    )


class GoodsPriceSnapshot(Base, IdTimestampMixin):
    """产地行情快照：价格类不做内容去重，按时序留档。

    同一 `(source, category, region, variety, sample_at)` 幂等；`category`
    区分产地价/化肥/农药/指数，同名品种在不同分类下语义不同。
    """

    __tablename__ = "goods_price_snapshot"
    __snowflake_module__ = SnowflakeModule.GOODS_PRICE_SNAPSHOT

    source: Mapped[str] = mapped_column(String(32), index=True)
    category: Mapped[str] = mapped_column(String(16), default=PRICE_CATEGORY_PRODUCE, index=True)
    region: Mapped[str] = mapped_column(String(64))
    variety: Mapped[str] = mapped_column(String(64))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    unit: Mapped[str] = mapped_column(String(16), default="元/斤")
    sample_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    raw: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)

    __table_args__ = (
        UniqueConstraint(
            "source",
            "category",
            "region",
            "variety",
            "sample_at",
            name="uq_price_source_cat_region_variety_at",
        ),
        Index("ix_price_variety_sample_at", "variety", "sample_at"),
        Index("ix_price_category_sample_at", "category", "sample_at"),
    )


class CollectFilterRule(Base, IdTimestampMixin):
    """过滤规则（用户配置）；内置规则在代码层，带 rule_code + version。"""

    __tablename__ = "collect_filter_rule"
    __snowflake_module__ = SnowflakeModule.COLLECT_FILTER_RULE

    name: Mapped[str] = mapped_column(String(64))
    rule_code: Mapped[str] = mapped_column(String(32), index=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, default=dict)
    enabled: Mapped[bool] = mapped_column(default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


class CollectSetting(Base, IdTimestampMixin):
    """采集开关（单行配置）：总开关 + 被停用的采集器 code 列表。

    采集监控页「一键关停回退人工录入」的持久化位置；空表即默认（全开）。
    """

    __tablename__ = "collect_setting"
    __snowflake_module__ = SnowflakeModule.COLLECT_SETTING

    enabled: Mapped[bool] = mapped_column(default=True)
    disabled_collectors: Mapped[list[str]] = mapped_column(JSON_VARIANT, default=list)
    # 登录态待人工处理（blocked_login）：collector_code → failure_kind。
    # 持久保留、不随 TTL 过期；只能走手动解除接口清掉。
    login_holds: Mapped[dict[str, str]] = mapped_column(JSON_VARIANT, default=dict)



class CollectTranscriptChunk(Base, IdTimestampMixin):
    """转写片级缓存：同一音频字节（sha256）重跑不再付费；按 engine 隔离。"""

    __tablename__ = "collect_transcript_chunk"
    __snowflake_module__ = SnowflakeModule.COLLECT_TRANSCRIPT_CHUNK

    audio_sha256: Mapped[str] = mapped_column(String(64))
    engine: Mapped[str] = mapped_column(String(32), default="deepseek")
    text: Mapped[str] = mapped_column(Text)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    chunk_seconds: Mapped[int] = mapped_column(Integer, default=100)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    platform: Mapped[str] = mapped_column(String(32), default="")
    source_item_id: Mapped[str] = mapped_column(String(64), default="")

    __table_args__ = (
        UniqueConstraint("audio_sha256", "engine", name="uq_collect_transcript_chunk_audio_engine"),
    )


class CollectTranscriptUsage(Base, IdTimestampMixin):
    """转写用量流水：每次 DeepSeek 成功调用记一行（成本可追溯）。"""

    __tablename__ = "collect_transcript_usage"
    __snowflake_module__ = SnowflakeModule.COLLECT_TRANSCRIPT_USAGE

    provider: Mapped[str] = mapped_column(String(32), default="deepseek")
    model: Mapped[str] = mapped_column(String(64), default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
