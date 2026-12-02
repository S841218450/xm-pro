"""masterdata 模块 ORM：果园、地块、品种（M0 主数据闭环三张表）。

- 主数据统一软删（deleted_at 置位），列表/详情一律过滤已删；
- plot.boundary_geojson 存 GeoJSON（PG 上 JSONB，SQLite 测试退化 JSON）；
- tree/planting_batch/employee 等后续表就绪时在本模块追加。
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
