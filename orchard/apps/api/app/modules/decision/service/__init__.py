"""采集模块业务入口：按资源拆分后统一 re-export（调用点不感知拆分）。"""

from .catalog import list_collectors_out
from .infos import get_info, list_infos, set_read
from .plans import (
    create_plan,
    disable_plan,
    get_plan_detail,
    list_plans,
    trigger_plan,
    update_plan,
)
from .prices import get_series, list_varieties
from .runs import get_run_detail, get_run_status, list_run_statuses, list_runs

__all__ = [
    "create_plan",
    "disable_plan",
    "get_plan_detail",
    "get_series",
    "list_varieties",
    "get_run_detail",
    "get_info",
    "get_run_status",
    "list_infos",
    "list_run_statuses",
    "list_collectors_out",
    "list_plans",
    "list_runs",
    "set_read",
    "trigger_plan",
    "update_plan",
]
