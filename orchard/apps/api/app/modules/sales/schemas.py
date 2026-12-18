"""sales 出入参模型（V1 最小口径）。

列表出参只带表格列（接口规范 §3）；金额 `NUMERIC(12,2)`、数量
`NUMERIC(12,3)`，全程 Decimal 禁 float。`farm_id` 仅全局账号创建时必填
（范围账号一律以登录归属为准，不接受前端传参放宽，H5-0 §2）。
"""

from datetime import datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams


class SalesOrderQuery(PageParams):
    """V1 最小：仅分页；品类/客户/时间过滤随看板批次再加。"""


class SalesOrderIn(BaseModel):
    farm_id: str | None = Field(
        default=None,
        max_length=32,
        description="台账归属果园；范围账号忽略此参，全局账号必填",
    )
    category: str = Field(min_length=1, max_length=64, description="品类，如 红富士")
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3, description="数量 kg")
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2, description="金额 元")
    occurred_at: AwareDatetime
    paid: bool = Field(default=False, description="已收=true；未收进欠款视图")
    customer_id: str | None = Field(default=None, max_length=32)


class SalesOrderPaidUpdate(BaseModel):
    """台账不可改账（记录簿红线）：V1 仅允许翻转已收/未收标记。"""

    paid: bool


class SalesOrderOut(BaseModel):
    """列表出参：表格列 + 主键。"""

    id: str
    category: str
    quantity: Decimal
    amount: Decimal
    occurred_at: datetime
    paid: bool
    customer_id: str | None = None

    model_config = ConfigDict(from_attributes=True)


class SalesOrderDetailOut(SalesOrderOut):
    farm_id: str
    created_at: datetime
