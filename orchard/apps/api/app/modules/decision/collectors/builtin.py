"""内置采集器声明（能力矩阵）。

解析器（`parser_key`）在执行侧接线；`packages/extractor` 的 JS 运行时选型
（A1/A2/A3）尚未定稿，本批只声明不实现抓取。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from .base import CollectorSpec, CollectorType, PaginationKind, RiskLevel
from .registry import register


class GovParams(BaseModel):
    """政务站群：同一 CMS（TRS）的多站点列表。"""

    model_config = {"extra": "forbid"}

    sites: list[str] = Field(min_length=1, max_length=20, description="目标站点域名或栏目 URL")
    page_size: int = Field(default=20, ge=10, le=50)


class HuiNongParams(BaseModel):
    model_config = {"extra": "forbid"}

    regions: list[str] = Field(min_length=1, description="产地（省/市/区县）")
    varieties: list[str] = Field(min_length=1, description="品种")
    page_size: int = Field(default=20, ge=10, le=50)


class PfscMetaParams(BaseModel):
    model_config = {"extra": "forbid"}

    markets: list[str] = Field(default_factory=list, description="批发市场（空=全部）")


class JdDetailParams(BaseModel):
    model_config = {"extra": "forbid"}

    goods_ids: list[str] = Field(min_length=1, max_length=50)


class WeatherParams(BaseModel):
    model_config = {"extra": "forbid"}

    regions: list[str] = Field(min_length=1, description="区县名称，如 青秀区/兴宾区")


GOV = register(
    CollectorSpec(
        code="gx_gov",
        name="广西涉农政务站群",
        collector_type=CollectorType.HTTP_LIST,
        risk_level=RiskLevel.LOW,
        pagination_kind=PaginationKind.PAGE,
        params_schema=GovParams,
        available_fields=["title", "publish_time", "source_name", "summary", "source_url"],
        required_fields=["title", "source_url"],
        default_params={"sites": ["http://nynct.gxzf.gov.cn"], "page_size": 20},
        parser_key="gov_trs",
        notes="TRS 纯静态，一个通用解析器覆盖；不存原文，只存摘要",
    )
)

HUI_NONG = register(
    CollectorSpec(
        code="hui_nong",
        name="惠农网产地行情",
        collector_type=CollectorType.HTTP_LIST,
        risk_level=RiskLevel.MEDIUM,
        pagination_kind=PaginationKind.PAGE,
        params_schema=HuiNongParams,
        available_fields=[
            "title",
            "region",
            "variety",
            "price",
            "sample_date",
            "source_url",
        ],
        required_fields=["region", "variety", "price", "sample_date", "source_url"],
        default_params={"regions": ["武鸣区"], "varieties": ["沃柑"], "page_size": 20},
        parser_key="hui_nong_list",
        notes="卖家挂牌价，UI 需标注口径；价格按时序入库，不做内容去重",
    )
)

PFSC = register(
    CollectorSpec(
        code="pfsc_meta",
        name="全国农产品批发市场价格信息系统（仅元数据）",
        collector_type=CollectorType.HTTP_LIST,
        risk_level=RiskLevel.MEDIUM,
        pagination_kind=PaginationKind.NONE,
        params_schema=PfscMetaParams,
        available_fields=["market_name", "variety", "source_url"],
        required_fields=["market_name", "variety", "source_url"],
        default_params={"markets": []},
        parser_key="pfsc_meta",
        notes="价格接口有图形验证码，不自动采集；南宁批发价走人工录入",
    )
)

JD = register(
    CollectorSpec(
        code="jd_detail",
        name="京东商品详情（浏览器兜底）",
        collector_type=CollectorType.BROWSER_DETAIL,
        risk_level=RiskLevel.HIGH,
        pagination_kind=PaginationKind.NONE,
        params_schema=JdDetailParams,
        available_fields=["goods_name", "spec", "price", "sample_at", "source_url"],
        required_fields=["goods_name", "price", "sample_at", "source_url"],
        default_params={"goods_ids": []},
        parser_key="jd_detail",
        notes="仅已知商品 URL 低频渲染；不逆向签名、不绕验证码",
    )
)

WEATHER = register(
    CollectorSpec(
        code="weather_alarm",
        name="气象灾害预警（P2）",
        collector_type=CollectorType.HTTP_LIST,
        risk_level=RiskLevel.LOW,
        pagination_kind=PaginationKind.PAGE,
        params_schema=WeatherParams,
        available_fields=["region", "alarm_type", "level", "published_at", "detail_url"],
        required_fields=["region", "alarm_type", "published_at", "detail_url"],
        default_params={"regions": ["青秀区", "兴宾区"]},
        parser_key="weather_alarm",
        notes="P2 排期，默认不启用",
        enabled=False,
    )
)
