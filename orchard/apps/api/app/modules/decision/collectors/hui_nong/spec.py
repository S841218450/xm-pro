"""惠农网产地行情：区县级日更挂牌价（价格按时序入库，不做内容去重）。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel


class HuiNongParams(BaseModel):
    model_config = {"extra": "forbid"}

    regions: list[str] = Field(min_length=1, description="产地（省/市/区县）")
    varieties: list[str] = Field(min_length=1, description="品种")
    page_size: int = Field(default=20, ge=10, le=50)


SPEC = CollectorSpec(
    code="hui_nong",
    name="惠农网产地行情",
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.MEDIUM,
    pagination_kind=PaginationKind.PAGE,
    params_schema=HuiNongParams,
    available_fields=["title", "region", "variety", "price", "sample_date", "source_url"],
    required_fields=["region", "variety", "price", "sample_date", "source_url"],
    default_params={"regions": ["武鸣区"], "varieties": ["沃柑"], "page_size": 20},
    parser_key="hui_nong_list",
    dedupe_kind=DedupeKind.SAMPLE,
    notes="卖家挂牌价，UI 需标注口径",
)
