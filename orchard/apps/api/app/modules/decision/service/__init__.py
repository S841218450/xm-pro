"""采集模块业务入口：按资源拆分后统一 re-export（调用点不感知拆分）。"""

from .catalog import list_collectors_out
from .infos import create_info, get_info, list_infos, set_read
from .monitor import monitor_overview, trigger_collector, update_switches
from .plans import (
    create_plan,
    disable_plan,
    get_plan_detail,
    list_plans,
    trigger_plan,
    update_plan,
)
from .prices import create_price, get_series, list_varieties
from .runs import (
    get_asset_detail,
    get_run_detail,
    get_run_filters,
    get_run_keywords,
    get_run_raw,
    get_run_status,
    list_run_raw,
    list_run_statuses,
    list_runs,
)

__all__ = [
    "create_info",
    "create_plan",
    "create_price",
    "disable_plan",
    "get_info",
    "get_asset_detail",
    "get_plan_detail",
    "get_run_detail",
    "get_run_filters",
    "get_run_keywords",
    "get_run_raw",
    "get_run_status",
    "get_series",
    "list_collectors_out",
    "list_infos",
    "list_plans",
    "list_run_raw",
    "list_run_statuses",
    "list_runs",
    "list_varieties",
    "monitor_overview",
    "set_read",
    "trigger_collector",
    "trigger_plan",
    "update_plan",
    "update_switches",
]
