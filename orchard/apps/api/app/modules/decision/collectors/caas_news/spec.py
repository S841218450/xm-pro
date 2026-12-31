"""中国农科院要闻：前沿科研动态（research 类资讯）。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class CaasParams(BaseModel):
    model_config = {"extra": "forbid"}

    list_url: str = Field(
        default="https://www.caas.cn/xwzx/nkyw/index.htm",
        max_length=200,
        description="农科院要闻栏目（URL 为 uuid 命名，无 index_N 规律，只取首页）",
    )


SPEC = CollectorSpec(
    code="caas_news",
    name="中国农科院要闻",
    target_kind=TargetKind.NEWS,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=CaasParams,
    available_fields=["title", "source_url", "published_at"],
    required_fields=["title", "source_url"],
    default_params={"list_url": "https://www.caas.cn/xwzx/nkyw/index.htm"},
    parser_key="caas_list",
    dedupe_kind=DedupeKind.URL,
    info_type="research",
    notes="详情 URL 用 uuid 命名（不含日期），发布日期在列表行的 script 里",
)

SPEC.param_ui = {
    "list_url": {"label": "农科院要闻栏目"},
}
