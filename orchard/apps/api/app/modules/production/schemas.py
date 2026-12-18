"""production 出入参模型（简化口径）。

字段只存英文短码/UTC 时间/ISO 8601；金额重量类用量力 Decimal，禁 float。
列表出参只带表格列，明细出参才给全量业务字段（接口规范 §3）。
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.core.http.pagination import PageParams
from app.modules.media.schemas import MediaAssetOut

TaskType = Literal["prune", "fertilize", "irrigate", "spray", "bag", "harvest", "other"]
TaskStatus = Literal["planned", "assigned", "doing", "done", "canceled"]
ScoutingSeverity = Literal["low", "medium", "high"]
WorkRecordKind = Literal["pesticide", "fertilizer"]
ReportEffect = Literal["better", "same", "worse", "unknown"]


# ---- 查询参数 ----


class WorkPlanQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=128, description="标题模糊过滤")
    plot_id: str | None = Field(default=None, max_length=32)
    season: str | None = Field(default=None, max_length=16)


class WorkTaskQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=128, description="任务标题模糊过滤")
    status: TaskStatus | None = Field(default=None)
    type: TaskType | None = Field(default=None)
    plot_id: str | None = Field(default=None, max_length=32)
    plan_id: str | None = Field(default=None, max_length=32)
    assignee_id: str | None = Field(default=None, max_length=32)


class ScoutingRecordQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=64, description="问题类型模糊过滤")
    plot_id: str | None = Field(default=None, max_length=32)
    severity: ScoutingSeverity | None = Field(default=None)


class WorkRecordQuery(PageParams):
    keyword: str | None = Field(default=None, max_length=128, description="药名/肥名模糊过滤")
    plot_id: str | None = Field(default=None, max_length=32)
    kind: WorkRecordKind | None = Field(default=None)


# ---- 生产计划 ----


class WorkPlanIn(BaseModel):
    plot_id: str = Field(min_length=1, max_length=32, description="地块 id（farm_id 由地块推导）")
    season: str = Field(min_length=1, max_length=16, description="季度/季节，如 2026春")
    title: str = Field(min_length=1, max_length=128)
    start_at: AwareDatetime
    end_at: AwareDatetime
    remark: str | None = Field(default=None, max_length=255)


class WorkPlanUpdate(BaseModel):
    plot_id: str | None = Field(default=None, min_length=1, max_length=32)
    season: str | None = Field(default=None, min_length=1, max_length=16)
    title: str | None = Field(default=None, min_length=1, max_length=128)
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    remark: str | None = Field(default=None, max_length=255)


class WorkPlanOut(BaseModel):
    """列表出参：表格列 + 主键。"""

    id: str
    plot_id: str
    season: str
    title: str
    start_at: datetime
    end_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkPlanDetailOut(WorkPlanOut):
    farm_id: str
    remark: str | None = None
    created_at: datetime


# ---- 农事排产（任务） ----


class WorkTaskIn(BaseModel):
    plan_id: str | None = Field(default=None, max_length=32)
    plot_id: str = Field(min_length=1, max_length=32)
    type: TaskType
    title: str = Field(min_length=1, max_length=128)
    assignee_id: str | None = Field(default=None, max_length=32)
    planned_at: AwareDatetime
    status: TaskStatus = Field(default="planned")
    remark: str | None = Field(default=None, max_length=255)


class WorkTaskUpdate(BaseModel):
    plan_id: str | None = Field(default=None, max_length=32)
    plot_id: str | None = Field(default=None, min_length=1, max_length=32)
    type: TaskType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=128)
    assignee_id: str | None = Field(default=None, max_length=32)
    planned_at: AwareDatetime | None = None
    status: TaskStatus | None = None
    remark: str | None = Field(default=None, max_length=255)


class WorkTaskOut(BaseModel):
    """列表出参：排产表格列 + 主键。"""

    id: str
    plan_id: str | None = None
    plot_id: str
    type: str
    title: str
    assignee_id: str | None = None
    planned_at: datetime
    status: str
    progress: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkTaskDetailOut(WorkTaskOut):
    farm_id: str
    done_at: datetime | None = None
    remark: str | None = None
    created_at: datetime


# ---- 巡园/病虫害记录 ----


class ScoutingRecordIn(BaseModel):
    plot_id: str = Field(min_length=1, max_length=32)
    found_at: AwareDatetime
    issue_type: str = Field(min_length=1, max_length=64)
    severity: ScoutingSeverity = Field(default="low")
    note: str | None = Field(default=None, max_length=255)


class ScoutingRecordUpdate(BaseModel):
    plot_id: str | None = Field(default=None, min_length=1, max_length=32)
    found_at: AwareDatetime | None = None
    issue_type: str | None = Field(default=None, min_length=1, max_length=64)
    severity: ScoutingSeverity | None = None
    note: str | None = Field(default=None, max_length=255)


class ScoutingRecordOut(BaseModel):
    id: str
    plot_id: str
    found_at: datetime
    issue_type: str
    severity: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScoutingRecordDetailOut(ScoutingRecordOut):
    farm_id: str
    note: str | None = None
    created_at: datetime


# ---- 用药/施肥记录 ----


class WorkRecordIn(BaseModel):
    plot_id: str = Field(min_length=1, max_length=32)
    kind: WorkRecordKind
    material_name: str = Field(min_length=1, max_length=128, description="农药名/肥料名")
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit: str = Field(min_length=1, max_length=16)
    amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="金额 元（现金流水制选填，进支出聚合）",
    )
    operator_employee_id: str | None = Field(
        default=None, max_length=32, description="操作人（家人名单选择器，不硬绑登录账号）"
    )
    operated_at: AwareDatetime
    note: str | None = Field(default=None, max_length=255)


class WorkRecordUpdate(BaseModel):
    plot_id: str | None = Field(default=None, min_length=1, max_length=32)
    kind: WorkRecordKind | None = None
    material_name: str | None = Field(default=None, min_length=1, max_length=128)
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=3)
    unit: str | None = Field(default=None, min_length=1, max_length=16)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    operator_employee_id: str | None = Field(default=None, max_length=32)
    operated_at: AwareDatetime | None = None
    note: str | None = Field(default=None, max_length=255)


class WorkRecordOut(BaseModel):
    id: str
    plot_id: str
    kind: str
    material_name: str
    quantity: Decimal
    unit: str
    amount: Decimal | None = None
    operated_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WorkRecordDetailOut(WorkRecordOut):
    farm_id: str
    task_id: str | None = None
    effect: str | None = None
    operator_employee_id: str | None = None
    note: str | None = None
    created_at: datetime


# ---- 任务上报（追加式） ----


class TaskReportMaterialIn(BaseModel):
    """一次上报追加的用药/施肥明细（0..n 条）。"""

    kind: WorkRecordKind
    material_name: str = Field(min_length=1, max_length=128)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit: str = Field(min_length=1, max_length=16)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)


class TaskReportIn(BaseModel):
    """上报入参：进度必填，其余选填；complete 与 progress=100 等价。"""

    progress: int = Field(ge=0, le=100)
    complete: bool = Field(default=False, description="显式完成，等价于 progress=100")
    reported_at: AwareDatetime | None = None
    note: str | None = Field(default=None, max_length=255)
    effect: ReportEffect | None = None
    effect_note: str | None = Field(default=None, max_length=255)
    operator_employee_id: str | None = Field(default=None, max_length=32)
    photo_asset_ids: list[str] = Field(default_factory=list, max_length=3)
    materials: list[TaskReportMaterialIn] = Field(default_factory=list, max_length=20)


class TaskReportQuery(PageParams):
    pass


class TaskReportOut(BaseModel):
    """上报历史条目：不内嵌材料明细（材料走记录接口）。"""

    id: str
    task_id: str | None = None
    progress: int
    effect: str | None = None
    effect_note: str | None = None
    note: str | None = None
    operator_employee_id: str | None = None
    reported_at: datetime
    source: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskStatusOut(BaseModel):
    """上报后的任务最新状态。"""

    id: str
    status: str
    progress: int
    done_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class TaskReportResultOut(BaseModel):
    """上报响应：上报摘要 + 任务最新状态 + 已绑定媒体 URL。"""

    report: TaskReportOut
    task: TaskStatusOut
    media: list[MediaAssetOut]
