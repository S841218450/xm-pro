"""中国农业农村信息网「最新资讯」：日频综合资讯源。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class AgriInfoParams(BaseModel):
    model_config = {"extra": "forbid"}

    list_url: str = Field(
        default="http://www.agri.cn/zx/zxfb/",
        max_length=200,
        description="最新资讯栏目（第 N 页为 index_{N-1}.htm）",
    )


SPEC = CollectorSpec(
    code="agri_info",
    name="中国农业农村信息网",
    target_kind=TargetKind.NEWS,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=AgriInfoParams,
    available_fields=["title", "source_url", "published_at", "summary"],
    required_fields=["title", "source_url"],
    default_params={"list_url": "http://www.agri.cn/zx/zxfb/"},
    parser_key="agri_list",
    dedupe_kind=DedupeKind.URL,
    info_type="news",
    notes="与农业农村部同源稿件较多，靠 URL 指纹去重；站内偶有 2021 年旧公告，新颖度由发布时间兜底",
)

SPEC.param_ui = {
    "list_url": {"label": "最新资讯栏目"},
}
