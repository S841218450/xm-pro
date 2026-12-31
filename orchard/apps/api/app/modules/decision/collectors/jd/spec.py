"""京东商品详情：已知 URL 低频渲染，仅用于农资价格兜底。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class JdDetailParams(BaseModel):
    model_config = {"extra": "forbid"}

    goods_ids: list[str] = Field(min_length=1, max_length=50)


SPEC = CollectorSpec(
    code="jd_detail",
    name="京东商品详情（浏览器兜底）",
    target_kind=TargetKind.AGRI_INPUT,
    collector_type=CollectorType.BROWSER_DETAIL,
    risk_level=RiskLevel.HIGH,
    pagination_kind=PaginationKind.NONE,
    params_schema=JdDetailParams,
    available_fields=["goods_name", "spec", "price", "sample_at", "source_url"],
    required_fields=["goods_name", "price", "sample_at", "source_url"],
    default_params={"goods_ids": []},
    parser_key="jd_detail",
    dedupe_kind=DedupeKind.SAMPLE,
    notes="实现已就位：首页→goods_ids 详情；持登录态 cookie，待 B0 实测后 enabled 开启",
    requires_browser=True,
    requires_credential=True,
    enabled=False,
)

SPEC.param_ui = {
    "goods_ids": {"label": "商品 goods_id 列表"},
}
