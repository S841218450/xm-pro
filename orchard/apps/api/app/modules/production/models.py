"""production 简化版 ORM：生产计划、农事排产、巡园、用药/施肥记录。

口径（docs/决策/2026-12-17-生产模块简化-计划排产与田间记录.md）：
- 只保留五类能力；不做通用执行记录（工时/照片/用料 JSONB）、派工/改派留痕、
  农事日历与任务提醒；
- 用药与施肥共用 `work_record`，按 `kind` 区分；`quantity` 为 NUMERIC(12,3)；
- `farm_id` 一律由地块推导，service 显式赋值（不使用数据库默认值）；
- `work_record.operator_employee_id` 记录操作人（家人名单选择器，H5-0），
  记录不硬绑登录账号。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

# 任务类型 / 状态 / 巡园严重度 / 田间记录类型：只存英文短码
TASK_TYPES = ("prune", "fertilize", "irrigate", "spray", "bag", "harvest", "other")
TASK_STATUSES = ("planned", "assigned", "doing", "done", "canceled")
SCOUTING_SEVERITIES = ("low", "medium", "high")
WORK_RECORD_KINDS = ("pesticide", "fertilizer")


class WorkPlan(Base, IdTimestampMixin):
    """生产计划：按地块 + 季度制定的种植/管理计划。"""

    __tablename__ = "work_plan"
    __snowflake_module__ = SnowflakeModule.WORK_PLAN

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plot.id"), index=True)
    season: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(128))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    remark: Mapped[str | None] = mapped_column(String(255))


class WorkTask(Base, IdTimestampMixin):
    """农事排产：一条任务 = 地块 + 类型 + 负责人 + 计划时间 + 状态。"""

    __tablename__ = "work_task"
    __snowflake_module__ = SnowflakeModule.WORK_TASK

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    plan_id: Mapped[str | None] = mapped_column(ForeignKey("work_plan.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plot.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(128))
    assignee_id: Mapped[str | None] = mapped_column(ForeignKey("employee.id"), index=True)
    planned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(16), default="planned", server_default="planned")
    remark: Mapped[str | None] = mapped_column(String(255))


class ScoutingRecord(Base, IdTimestampMixin):
    """巡园/病虫害记录：只记录观察结果，不做自动诊断或开方。"""

    __tablename__ = "scouting_record"
    __snowflake_module__ = SnowflakeModule.SCOUTING_RECORD

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plot.id"), index=True)
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    issue_type: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16), default="low", server_default="low")
    note: Mapped[str | None] = mapped_column(String(255))


class WorkRecord(Base, IdTimestampMixin):
    """田间作业记录：用药（pesticide）与施肥（fertilizer）共表，按 kind 区分。"""

    __tablename__ = "work_record"
    __snowflake_module__ = SnowflakeModule.WORK_RECORD

    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plot.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    material_name: Mapped[str] = mapped_column(String(128))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit: Mapped[str] = mapped_column(String(16))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # 金额 元（现金流水制，选填）
    operator_employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employee.id"), index=True
    )
    operated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    note: Mapped[str | None] = mapped_column(String(255))
