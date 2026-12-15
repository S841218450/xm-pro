"""masterdata 模块 ORM：果园、地块、品种（M0）+ 员工、客户（M1）。

- 主数据统一软删（deleted_at 置位），列表/详情一律过滤已删；
- plot.boundary_geojson 存 GeoJSON（PG 上 JSONB，SQLite 测试退化 JSON）；
- status/type 只存英文短码（数据模型 §7），中文文案在前端映射；
- tree/planting_batch 等后续表就绪时在本模块追加。
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


class Farm(Base, IdTimestampMixin):
    """果园/基地。首版单果园，但按多果园建模（核心表预留 farm_id）。"""

    __tablename__ = "farm"
    __snowflake_module__ = SnowflakeModule.FARM

    name: Mapped[str] = mapped_column(String(64), index=True)
    area_mu: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))  # 面积（亩）
    address: Mapped[str | None] = mapped_column(String(255))
    contact: Mapped[str | None] = mapped_column(String(64))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class Plot(Base, IdTimestampMixin):
    """地块：属于某个果园；边界 GeoJSON。"""

    __tablename__ = "plot"
    __snowflake_module__ = SnowflakeModule.PLOT

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    area_mu: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    boundary_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT)
    soil_type: Mapped[str | None] = mapped_column(String(32))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class CropVariety(Base, IdTimestampMixin):
    """品种（苹果/梨/桃/柑橘等）：采收批次、种植批次引用。"""

    __tablename__ = "crop_variety"
    __snowflake_module__ = SnowflakeModule.CROP_VARIETY

    name: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str | None] = mapped_column(String(32))  # 大类（仁果/核果/柑橘…）
    maturity_days: Mapped[int | None] = mapped_column()  # 成熟期天数
    remark: Mapped[str | None] = mapped_column(String(255))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class Employee(Base, IdTimestampMixin):
    """员工/临时工档案：农事任务派工、执行记录引用。"""

    __tablename__ = "employee"
    __snowflake_module__ = SnowflakeModule.EMPLOYEE

    name: Mapped[str] = mapped_column(String(64), index=True)
    phone: Mapped[str | None] = mapped_column(String(32))
    role: Mapped[str | None] = mapped_column(String(32))  # 岗位：果园管理/临时工/技术员…
    status: Mapped[str] = mapped_column(
        String(16), default="active", server_default="active"
    )  # active 在职 / inactive 停用
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class Customer(Base, IdTimestampMixin):
    """客户档案（批发/团购/个人）：销售台账引用。"""

    __tablename__ = "customer"
    __snowflake_module__ = SnowflakeModule.CUSTOMER

    name: Mapped[str] = mapped_column(String(64), index=True)
    phone: Mapped[str | None] = mapped_column(String(32))
    type: Mapped[str] = mapped_column(
        String(16), default="individual", server_default="individual"
    )  # wholesale 批发 / group 团购 / individual 个人
    level: Mapped[str | None] = mapped_column(String(16))  # A 重点 / B 常规 / C 零散
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
