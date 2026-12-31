"""惠农网产地行情：SSR 列表页（区县级挂牌价），价格按时序入库、不做内容去重。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class HuiNongParams(BaseModel):
    """`list_urls` 是第 1 页 URL（用户在站点按产地/品种筛选后复制）。

    翻页规则：URL 含 `{page}` 占位时按占位替换；否则把结尾的 `-1/` 换成 `-{page}/`
    （惠农网 cdlist 约定）。都不满足则只抓第 1 页。
    """

    model_config = {"extra": "forbid"}

    list_urls: list[str] = Field(
        min_length=1,
        max_length=20,
        description="行情列表第 1 页 URL，例如 https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/",
    )


SPEC = CollectorSpec(
    code="hui_nong",
    name="惠农网产地行情",
    target_kind=TargetKind.PRODUCE_PRICE,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.MEDIUM,
    pagination_kind=PaginationKind.PAGE,
    params_schema=HuiNongParams,
    available_fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
    required_fields=["region", "variety", "price", "sample_date", "source_url"],
    default_params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
    parser_key="hui_nong_list",
    dedupe_kind=DedupeKind.SAMPLE,
    notes="卖家挂牌价，UI 需标注口径；同采样时刻幂等，不同时刻全部保留",
    param_ui={
        "list_urls": {
            "label": "行情列表第 1 页 URL",
            "description": "在站点按产地/品种筛选后复制第 1 页地址（可多个）",
        }
    },
)
