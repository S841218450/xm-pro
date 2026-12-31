"""全国农产品批发市场价格信息系统：只取市场/品种元数据。

价格接口前置图形验证码，不自动采集；南宁批发价走人工录入。
"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, PaginationKind, RiskLevel, TargetKind


class PfscMetaParams(BaseModel):
    model_config = {"extra": "forbid"}

    markets: list[str] = Field(default_factory=list, description="批发市场（空=全部）")


SPEC = CollectorSpec(
    code="pfsc_meta",
    name="批发市场价格信息系统（仅元数据）",
    target_kind=TargetKind.PRODUCE_PRICE,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.MEDIUM,
    pagination_kind=PaginationKind.NONE,
    params_schema=PfscMetaParams,
    available_fields=["market_name", "variety", "source_url"],
    required_fields=["market_name", "variety", "source_url"],
    default_params={"markets": []},
    parser_key="pfsc_meta",
    notes="仅元数据，暂无实现；价格有验证码不自动采",
    enabled=False,
)

SPEC.param_ui = {
    "markets": {"label": "批发市场（空=全部）"},
}
