"""广西涉农政务站群：同一 CMS（TRS）的自治区/市/区县三级站点。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, PaginationKind, RiskLevel, TargetKind


class GovParams(BaseModel):
    """政务站群：同 CMS 多站点列表，加 `sites` 即可扩站，不需写新采集器。"""

    model_config = {"extra": "forbid"}

    sites: list[str] = Field(min_length=1, max_length=20, description="站点域名或栏目 URL")
    page_size: int = Field(default=20, ge=10, le=50)
    # 站群内翻页文件名并不统一：自治区/市局用 index.shtml，青秀区用 index.html。
    # 第 N 页约定为「{stem}_{N-1}{ext}」；若该站无翻页，把子任务 max_pages_per_keyword 设为 1 即可。
    index_name: str = Field(
        default="index.shtml",
        max_length=32,
        pattern=r"^[A-Za-z0-9_.-]+$",
        description="列表首页文件名（翻页按其扩展名推导）",
    )


SPEC = CollectorSpec(
    code="gx_gov",
    name="广西涉农政务站群",
    target_kind=TargetKind.POLICY,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.PAGE,
    params_schema=GovParams,
    available_fields=["title", "publish_time", "source_name", "summary", "source_url"],
    required_fields=["title", "source_url"],
    default_params={"sites": ["http://nynct.gxzf.gov.cn"], "page_size": 20},
    parser_key="gov_trs",
    info_type="policy",
    notes="TRS 纯静态，一个通用解析器覆盖；只存摘要不存原文",
)

SPEC.param_ui = {
    "sites": {"label": "站点/栏目 URL 列表"},
    "page_size": {"label": "每页条数"},
    "index_name": {"label": "列表首页文件名"},
}
