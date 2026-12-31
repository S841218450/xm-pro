"""B 站视频搜索：WBI 签名的 web 搜索接口，按关键词翻页收视频主贴（批次 A1）。"""

from pydantic import BaseModel

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class BilibiliSearchParams(BaseModel):
    """搜索词走子任务 keywords（HTTP_SEARCH 必填），无额外参数。"""

    model_config = {"extra": "forbid"}


SPEC = CollectorSpec(
    code="bilibili_search",
    name="哔哩哔哩视频搜索",
    target_kind=TargetKind.KNOWLEDGE,
    collector_type=CollectorType.HTTP_SEARCH,
    risk_level=RiskLevel.MEDIUM,
    pagination_kind=PaginationKind.PAGE,
    params_schema=BilibiliSearchParams,
    available_fields=[
        "title",
        "source_url",
        "published_at",
        "summary",
        "author",
        "bvid",
        "play",
        "danmaku",
        "duration",
    ],
    required_fields=["title", "source_url"],
    default_params={},
    parser_key="bilibili_search",
    dedupe_kind=DedupeKind.URL,
    info_type="knowledge",
    notes="WBI 公开算法签名；关键词=搜索词；风控/空结果按空页熔断兜底；仅收公开视频摘要",
    transcription_platform="bilibili",
)
