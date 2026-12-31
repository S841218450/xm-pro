"""商务部「商务预报」地方监测：广西/南宁生产资料（化肥）地市级价格。

接口（2026-12 实测）：POST `/cif/moreReport.fhtml`，表单参数 nodeId/pageNo/pageSize，
返回 JSON（每页 6~50 条）。全国聚合流，本地条目稀少 → 列表只取 `[生产资料]`，
区域靠关键词（广西/南宁）过滤后才补抓正文。

注意：全国周报《国内重要生产资料价格情况》只有煤/油/钢、无化肥，
按调研结论化肥以统计局为准，该周报不单独立采集器。
"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class MofcomLocalParams(BaseModel):
    model_config = {"extra": "forbid"}

    node_id: str = Field(default="10400_10402_10360", max_length=64, description="地方监测栏目节点")
    page_size: int = Field(default=50, ge=6, le=50, description="每页条数（接口上限 50）")
    max_pages: int = Field(default=2, ge=1, le=10, description="单轮最多翻几页（全国聚合流）")


SPEC = CollectorSpec(
    code="mofcom_local",
    name="商务预报地方监测（广西/南宁）",
    target_kind=TargetKind.PRODUCE_PRICE,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=MofcomLocalParams,
    available_fields=["region", "variety", "price", "sample_date", "source_url"],
    required_fields=["region", "variety", "price", "sample_date", "source_url"],
    default_params={
        "node_id": "10400_10402_10360",
        "page_size": 50,
        "max_pages": 2,
    },
    parser_key="mofcom_local_list",
    detail_parser_key="mofcom_local_article",
    dedupe_kind=DedupeKind.SAMPLE,
    price_category="fertilizer",
    notes="地市化肥价（元/吨）；采样取监测期末日；关键词限定广西/南宁",
    param_ui={
        "node_id": {"label": "地方监测栏目节点", "description": "商务部网站栏目节点 ID"},
        "page_size": {"label": "每页条数", "description": "接口上限 50"},
        "max_pages": {"label": "单轮最多翻几页", "description": "全国聚合流，取少页即可"},
    },
)
