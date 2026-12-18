"""销售台账 ORM（V1 最小口径）：卖果收入一笔一条，只追加不物理删。

口径（docs/决策/2026-12-17-家庭经营定位-记录本模式与农户看板.md §5）：
- 赚赔只算已收（`paid=true` 求和），未收进欠款视图，不进赚赔；
- 更正走「作废 + 重开」（M1 批次），V1 仅可翻转已收/未收标记；
- 表名沿用数据模型规划（§4 `sales_order`），M1 再补 order_no/channel/
  settle_method/status 等字段，V1 不预建冗余列。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin


class SalesOrder(Base, IdTimestampMixin):
    """销售台账：一笔卖果收入 = 品类 + 数量 + 金额 + 时间 + 已收/未收 + 客户（可空）。"""

    __tablename__ = "sales_order"
    __snowflake_module__ = SnowflakeModule.SALES_ORDER

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    category: Mapped[str] = mapped_column(String(64))  # 品类，如 红富士
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))  # kg
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # 元
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    paid: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customer.id"), index=True)
