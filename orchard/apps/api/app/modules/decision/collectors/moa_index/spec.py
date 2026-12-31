"""农业农村部农产品批发价格 200 指数：日频 JSON 接口，趋势背景。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class MoaIndexParams(BaseModel):
    model_config = {"extra": "forbid"}

    url: str = Field(
        default="http://zdscxx.moa.gov.cn:8080/nyb/200zs",
        max_length=200,
        description="200 指数 JSON 接口（仅 HTTP，8080 端口 HTTPS 握手失败）",
    )


SPEC = CollectorSpec(
    code="moa_index",
    name="农业农村部 200 指数",
    target_kind=TargetKind.AGRI_INPUT,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=MoaIndexParams,
    available_fields=["variety", "price", "sample_date", "source_url"],
    required_fields=["variety", "price", "sample_date", "source_url"],
    default_params={"url": "http://zdscxx.moa.gov.cn:8080/nyb/200zs"},
    parser_key="moa_200zs",
    dedupe_kind=DedupeKind.SAMPLE,
    price_category="index",
    notes="指数点位（单位「点」），不是价格；单页 JSON，无翻页",
)

SPEC.param_ui = {
    "url": {"label": "200 指数接口"},
}
