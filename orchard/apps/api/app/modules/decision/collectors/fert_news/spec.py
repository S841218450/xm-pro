"""中肥网化肥资讯：农资行情周报/日报（news 类，只存标题与日期）。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class FertNewsParams(BaseModel):
    model_config = {"extra": "forbid"}

    list_url: str = Field(
        default="https://www.fert.cn/11002/",
        max_length=200,
        description="化肥价格行情栏目（单页约 21 条，无翻页）",
    )


SPEC = CollectorSpec(
    code="fert_news",
    name="中肥网化肥资讯",
    target_kind=TargetKind.AGRI_INPUT,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=FertNewsParams,
    available_fields=["title", "source_url", "published_at"],
    required_fields=["title", "source_url"],
    default_params={"list_url": "https://www.fert.cn/11002/"},
    parser_key="fert_list",
    dedupe_kind=DedupeKind.URL,
    info_type="news",
    notes="详情为 VIP 控制器，只取列表标题/日期；无翻页，日频新增 1~3 条",
)

SPEC.param_ui = {
    "list_url": {"label": "化肥行情栏目"},
}
