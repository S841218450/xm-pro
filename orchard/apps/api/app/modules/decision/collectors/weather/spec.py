"""气象灾害预警：中央气象台全量预警 JSON，区县白名单走子任务关键词。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, DedupeKind, PaginationKind, RiskLevel, TargetKind


class WeatherParams(BaseModel):
    model_config = {"extra": "forbid"}

    alarm_url: str = Field(
        default="http://product.weather.com.cn/alarm/grepalarm_cn.php",
        max_length=200,
        description="全量预警接口（一次返回全国约 850 条，无需翻页）",
    )


SPEC = CollectorSpec(
    code="weather_alarm",
    name="气象灾害预警",
    target_kind=TargetKind.WEATHER,
    collector_type=CollectorType.HTTP_LIST,
    risk_level=RiskLevel.LOW,
    pagination_kind=PaginationKind.NONE,
    params_schema=WeatherParams,
    available_fields=["region", "alarm_type", "level", "published_at", "detail_url"],
    required_fields=["region", "alarm_type", "published_at", "detail_url"],
    default_params={"alarm_url": "http://product.weather.com.cn/alarm/grepalarm_cn.php"},
    parser_key="weather_alarm",
    dedupe_kind=DedupeKind.URL,
    info_type="alarm",
    notes="区县白名单配在子任务关键词（如 青秀区/兴宾区）；全国 850 条靠关键词过滤后入库",
    param_ui={
        "alarm_url": {"label": "全国预警接口", "description": "一次返回全国约 850 条，无需翻页"}
    },
)
