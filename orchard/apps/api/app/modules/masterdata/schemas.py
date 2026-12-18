"""masterdata 模块出入参模型。金额/重量/面积一律 Decimal，禁止 float。"""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams

# ---- 状态/类型码值（英文短码，数据模型 §7） ----

EmployeeStatus = Literal["active", "inactive"]
CustomerType = Literal["wholesale", "group", "individual"]
CustomerLevel = Literal["A", "B", "C"]

# ---- 查询参数（GET 列表用） ----


class FarmQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64, description="名称模糊过滤")


class PlotQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)
    farm_id: str | None = Field(default=None, max_length=32, description="按果园过滤")


class VarietyQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64)


class EmployeeQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64, description="姓名/手机号模糊过滤")
    status: EmployeeStatus | None = Field(default=None, description="在职状态")


class CustomerQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64, description="名称/手机号模糊过滤")
    type: CustomerType | None = Field(default=None, description="客户类型")


# ---- 果园 ----


class FarmIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    area_mu: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    address: str | None = Field(default=None, max_length=255)
    contact: str | None = Field(default=None, max_length=64)


class FarmUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    area_mu: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    address: str | None = Field(default=None, max_length=255)
    contact: str | None = Field(default=None, max_length=64)


class FarmOut(BaseModel):
    id: str
    name: str
    area_mu: Decimal | None = None
    address: str | None = None
    contact: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- 地块 ----


class PlotIn(BaseModel):
    farm_id: str = Field(min_length=1, max_length=32, description="所属果园 id")
    name: str = Field(min_length=1, max_length=64)
    area_mu: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    boundary_geojson: dict[str, Any] | None = Field(default=None, description="地块边界 GeoJSON")
    soil_type: str | None = Field(default=None, max_length=32)


class PlotUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    area_mu: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    boundary_geojson: dict[str, Any] | None = Field(default=None)
    soil_type: str | None = Field(default=None, max_length=32)


class PlotOut(BaseModel):
    id: str
    farm_id: str
    name: str
    area_mu: Decimal | None = None
    boundary_geojson: dict[str, Any] | None = None
    soil_type: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- 品种 ----


class VarietyIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    category: str | None = Field(default=None, max_length=32)
    maturity_days: int | None = Field(default=None, ge=1, le=3650)
    remark: str | None = Field(default=None, max_length=255)


class VarietyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    category: str | None = Field(default=None, max_length=32)
    maturity_days: int | None = Field(default=None, ge=1, le=3650)
    remark: str | None = Field(default=None, max_length=255)


class VarietyOut(BaseModel):
    id: str
    name: str
    category: str | None = None
    maturity_days: int | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- 员工 ----

class EmployeeIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    role: str | None = Field(default=None, max_length=32, description="岗位")
    status: EmployeeStatus = Field(default="active")


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    role: str | None = Field(default=None, max_length=32)
    status: EmployeeStatus | None = Field(default=None)


class EmployeeOut(BaseModel):
    id: str
    name: str
    phone: str | None = None
    role: str | None = None
    status: EmployeeStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- 客户 ----

class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    type: CustomerType = Field(default="individual")
    level: CustomerLevel | None = Field(default=None)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=32)
    type: CustomerType | None = Field(default=None)
    level: CustomerLevel | None = Field(default=None)


class CustomerOut(BaseModel):
    id: str
    name: str
    phone: str | None = None
    type: CustomerType
    level: CustomerLevel | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

