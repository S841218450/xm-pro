"""农业农村部政策法规：政策主源（单页聚合，法规更新慢）。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class MoaParams(BaseModel):
    model_config = {"extra": "forbid"}

    list_url: str = Field(
        default="https://www.moa.gov.cn/gk/zcfg/",
        max_length=200,
        description="政策法规聚合页（栏目下无 index_N 翻页，只取首页）",
    )


SPEC = CollectorSpec(
    code="moa_gov",
    name="农业农村部政策法规",
    target_kind=TargetKind.POLICY,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=MoaParams,
    available_fields=["title", "source_url", "published_at", "summary"],
    required_fields=["title", "source_url"],
    default_params={"list_url": "https://www.moa.gov.cn/gk/zcfg/"},
    parser_key="moa_list",
    dedupe_kind=DedupeKind.URL,
    info_type="policy",
    notes="聚合页同时含法律/规章/意见，标题不带 title 属性时取标签内文字",
)

SPEC.param_ui = {
    "list_url": {"label": "政策法规聚合页"},
}
