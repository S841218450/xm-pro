"""气象灾害预警：weather.com.cn 区县级预警。"""

from pydantic import BaseModel, Field

from ..base import CollectorSpec, CollectorType, PaginationKind, RiskLevel


class WeatherParams(BaseModel):
    model_config = {"extra": "forbid"}

    regions: list[str] = Field(min_length=1, description="区县名称，如 青秀区/兴宾区")


SPEC = CollectorSpec(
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
    info_type="alarm",
    notes="P2 排期，默认不启用",
    enabled=False,
)
