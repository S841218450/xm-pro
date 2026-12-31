"""采集模块业务入口：按资源拆分后统一 re-export（调用点不感知拆分）。"""

from .catalog import list_collectors_out, list_target_kinds_out
from .infos import create_info, get_info, list_infos, set_read, transcribe_info
from .monitor import (
    monitor_overview,
    release_collector_login_hold,
    trigger_collector,
    update_switches,
)
from .plans import (
    create_plan,
    disable_plan,
    get_plan_detail,
    list_plans,
    trigger_plan,
    update_plan,
)
from .prices import create_price, get_series, list_varieties
from .probe import build_param_draft, probe_collector
from .rules import (
    create_rule,
    disable_rule,
    list_rules,
    test_rules,
    update_rule,
)
from .runs import (
    get_asset_detail,
    get_run_detail,
    get_run_filters,
    get_run_keywords,
    get_run_progress,
    get_run_raw,
    get_run_status,
    list_run_raw,
    list_run_statuses,
    list_runs,
)
from .workbench import funnel_summary, workbench_alerts

__all__ = [
    "build_param_draft",
    "create_info",
    "create_plan",
    "create_price",
    "create_rule",
    "disable_plan",
    "disable_rule",
    "funnel_summary",
    "get_asset_detail",
    "get_info",
    "get_plan_detail",
    "get_run_detail",
    "get_run_progress",
    "get_run_filters",
    "get_run_keywords",
    "get_run_raw",
    "get_run_status",
    "get_series",
    "list_collectors_out",
    "list_infos",
    "list_plans",
    "list_rules",
    "list_run_raw",
    "list_run_statuses",
    "list_runs",
    "list_target_kinds_out",
    "list_varieties",
    "monitor_overview",
    "probe_collector",
    "release_collector_login_hold",
    "set_read",
    "transcribe_info",
    "test_rules",
    "trigger_collector",
    "trigger_plan",
    "update_plan",
    "update_rule",
    "update_switches",
    "workbench_alerts",
]
