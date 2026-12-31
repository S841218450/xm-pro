"""B 站视频评论：按 BV 号/aid 采集评论主楼，CURSOR 型（pagination_str 不透明游标）。"""

from pydantic import BaseModel

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class BilibiliReplyParams(BaseModel):
    """评论采集无额外参数：关键词 = 视频 BV 号或 aid（一个关键词一个视频）。"""

    model_config = {"extra": "forbid"}


REPLY_SPEC = CollectorSpec(
    code="bilibili_reply",
    name="哔哩哔哩视频评论",
    target_kind=TargetKind.KNOWLEDGE,
    collector_type=CollectorType.HTTP_SEARCH,
    risk_level=RiskLevel.MEDIUM,
    pagination_kind=PaginationKind.CURSOR,
    params_schema=BilibiliReplyParams,
    available_fields=["title", "source_url", "published_at", "summary", "author", "rpid", "like"],
    required_fields=["title", "source_url"],
    default_params={},
    parser_key="bilibili_reply",
    dedupe_kind=DedupeKind.URL,
    info_type="knowledge",
    notes="关键词填视频 BV 号或 aid；主楼评论按 pagination_str 游标翻页；终止落四态枚举",
)
