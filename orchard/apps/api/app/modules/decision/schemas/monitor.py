"""采集监控（总览 / 开关）出入参。"""

from datetime import datetime

from pydantic import BaseModel, Field


class MonitorTodayOut(BaseModel):
    runs: int = 0
    succeeded: int = 0
    partial: int = 0
    failed: int = 0
    running: int = 0


class MonitorWeekOut(BaseModel):
    runs: int = 0
    succeeded: int = 0
    partial: int = 0


class MonitorCooldownOut(BaseModel):
    collector_code: str
    seconds_left: int


class MonitorLoginHoldOut(BaseModel):
    collector_code: str
    failure_kind: str


class LoginHoldReleaseOut(BaseModel):
    collector_code: str
    released: bool


class MonitorChannelOut(BaseModel):
    collector_code: str
    name: str
    risk_level: str
    enabled: bool
    available: bool = True
    last_status: str | None = None
    last_run_at: datetime | None = None


class MonitorOverviewOut(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list)
    today: MonitorTodayOut = Field(default_factory=MonitorTodayOut)
    week: MonitorWeekOut = Field(default_factory=MonitorWeekOut)
    cooldowns: list[MonitorCooldownOut] = Field(default_factory=list)
    login_holds: list[MonitorLoginHoldOut] = Field(default_factory=list)
    channels: list[MonitorChannelOut] = Field(default_factory=list)


class CollectSwitchIn(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list, max_length=20)


class CollectSwitchOut(BaseModel):
    enabled: bool
    disabled_collectors: list[str] = Field(default_factory=list)
    updated_at: datetime | None = None
