"""价格行情（产地价 / 农资价 / 指数）出入参。"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.core.http.pagination import PageParams

# 价格分类（与 models.PRICE_CATEGORIES 对应）：produce 产地价 / fertilizer 化肥 /
# pesticide 农药 / index 指数（如农业农村部 200 指数，`price` 存指数点位）
PriceCategory = Literal["produce", "fertilizer", "pesticide", "index"]


class PricePointOut(BaseModel):
    sample_at: datetime
    price: str  # Decimal 序列化为字符串，避免前端浮点丢精度
    unit: str


class PriceSummaryOut(BaseModel):
    count: int
    first_price: str | None = None
    latest_price: str | None = None
    min_price: str | None = None
    max_price: str | None = None
    change_pct: float | None = None


class PriceSeriesOut(BaseModel):
    variety: str
    region: str | None = None
    unit: str | None = None
    points: list[PricePointOut] = Field(default_factory=list)
    summary: PriceSummaryOut


class PriceVarietyOut(BaseModel):
    variety: str
    category: str
    regions: list[str] = Field(default_factory=list)
    samples: int
    latest_price: str
    latest_at: datetime
    unit: str


class PriceQuery(PageParams):
    variety: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    # 价格分类：不传则跨分类（兼容旧调用），前端按页签传 produce/fertilizer/pesticide
    category: PriceCategory | None = None
    days: int = Field(default=90, ge=1, le=3650)


class PriceManualIn(BaseModel):
    """人工录入一条价格（source 固定 manual，同一采样时刻幂等）。

    农资本地零售没有公开源，靠这里录；`spec`/`store` 先落 `raw` JSON，
    待字段稳定后再列化（调研 2026-12-11 §3.6）。
    """

    category: PriceCategory = "produce"
    variety: str = Field(min_length=1, max_length=64)
    region: str = Field(min_length=1, max_length=64)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    unit: str = Field(default="元/斤", min_length=1, max_length=16)
    sample_at: AwareDatetime
    source_url: str = Field(default="", max_length=500)
    spec: str | None = Field(default=None, max_length=64, description="包装/含量，如 50kg/袋")
    store: str | None = Field(default=None, max_length=64, description="经销商/门店")


class PriceSnapshotOut(BaseModel):
    id: str
    source: str
    category: str
    region: str
    variety: str
    price: str  # Decimal 序列化为字符串，避免前端浮点丢精度
    unit: str
    sample_at: datetime
