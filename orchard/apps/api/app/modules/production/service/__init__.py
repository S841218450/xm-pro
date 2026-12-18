"""production 业务入口：按资源拆分后统一 re-export。"""

from .plan import create_plan, delete_plan, get_plan, list_plans, update_plan
from .record import (
    create_work_record,
    delete_work_record,
    get_work_record,
    list_work_records,
    update_work_record,
)
from .report import list_task_reports, report_task
from .scouting import (
    create_scouting_record,
    delete_scouting_record,
    get_scouting_record,
    list_scouting_records,
    update_scouting_record,
)
from .task import create_task, delete_task, get_task, list_tasks, update_task

__all__ = [
    "create_plan",
    "create_scouting_record",
    "create_task",
    "create_work_record",
    "delete_plan",
    "delete_scouting_record",
    "delete_task",
    "delete_work_record",
    "get_plan",
    "get_scouting_record",
    "get_task",
    "get_work_record",
    "list_plans",
    "list_scouting_records",
    "list_task_reports",
    "list_tasks",
    "list_work_records",
    "report_task",
    "update_plan",
    "update_scouting_record",
    "update_task",
    "update_work_record",
]
