"""农事任务状态机：状态、进度与 done_at 的统一迁移。

规则（docs/决策/2026-12-18-任务上报与执行记录-追加式记录与完成度.md）：
- planned/assigned → doing → done/canceled；
- done/canceled 为终态，不允许回退；
- done 必带 progress=100 与 done_at；非 done 不带 done_at；
- assigned 必须有负责人。
"""

from datetime import datetime

from app.core.http.error_codes import PROD_STATUS_TRANSITION_INVALID, VALIDATION_ERROR
from app.core.http.exceptions import BizError
from app.core.utils import utc_now

from ..models import WorkTask

# 同状态更新也允许（用于改标题等时携带 status），但不能从终态离开。
ALLOWED_STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "planned": frozenset({"planned", "assigned", "doing", "done", "canceled"}),
    "assigned": frozenset({"assigned", "planned", "doing", "done", "canceled"}),
    "doing": frozenset({"doing", "done", "canceled"}),
    "done": frozenset({"done"}),
    "canceled": frozenset({"canceled"}),
}


def apply_task_status(
    task: WorkTask, new_status: str, *, now: datetime | None = None
) -> None:
    """校验迁移并同步 status/progress/done_at/负责人约束。"""
    if new_status not in ALLOWED_STATUS_TRANSITIONS:
        raise BizError(PROD_STATUS_TRANSITION_INVALID, f"不支持的任务状态：{new_status}")
    if new_status not in ALLOWED_STATUS_TRANSITIONS[task.status]:
        raise BizError(
            PROD_STATUS_TRANSITION_INVALID,
            f"任务状态不允许从 {task.status} 变更为 {new_status}",
        )
    if new_status == "assigned" and not task.assignee_id:
        raise BizError(VALIDATION_ERROR, "状态 assigned 必须指定负责人")

    task.status = new_status
    if new_status == "done":
        task.progress = 100
        if task.done_at is None:
            task.done_at = now or utc_now()
    else:
        task.done_at = None


def ensure_assignee_for_status(task: WorkTask) -> None:
    """修改负责人后复查 assigned 约束（避免把负责人清空但状态仍是 assigned）。"""
    if task.status == "assigned" and not task.assignee_id:
        raise BizError(VALIDATION_ERROR, "状态 assigned 必须指定负责人")
