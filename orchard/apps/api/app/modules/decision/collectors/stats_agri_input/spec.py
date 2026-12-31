"""国家统计局旬报：全国农资（化肥 + 草甘膦）价格主源。

两级页面：发布列表页（找旬报）→ 正文表格（取农业生产资料 5 行）。
旬频、low 风险；价格为全国均价，不是本地零售（本地靠人工录入）。
"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class StatsParams(BaseModel):
    """`list_urls` 是发布列表页第 1 页（不是某篇旬报的正文 URL）。"""

    model_config = {"extra": "forbid"}

    list_urls: list[str] = Field(
        min_length=1,
        max_length=5,
        description="发布列表页，例如 https://www.stats.gov.cn/sj/zxfb/",
    )


SPEC = CollectorSpec(
    code="stats_agri_input",
    name="国家统计局旬报（农资）",
    target_kind=TargetKind.AGRI_INPUT,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=StatsParams,
    available_fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
    required_fields=["region", "variety", "price", "sample_date", "source_url"],
    default_params={"list_urls": ["https://www.stats.gov.cn/sj/zxfb/"]},
    parser_key="stats_list",
    detail_parser_key="stats_agri_table",
    dedupe_kind=DedupeKind.SAMPLE,
    price_category="fertilizer",
    notes="全国均价：尿素/磷肥/钾肥/复合肥 + 草甘膦；旬末日采样，spec 留完整品名",
    param_ui={
        "list_urls": {
            "label": "发布列表页",
            "description": "统计局发布列表第 1 页（不是某篇旬报正文）",
        }
    },
)
