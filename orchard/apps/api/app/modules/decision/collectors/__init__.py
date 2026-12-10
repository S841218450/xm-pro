"""采集器能力声明入口。"""

from .base import (
    PACING,
    Collector,
    CollectorSpec,
    CollectorType,
    FetchTarget,
    PacingProfile,
    PaginationKind,
    RiskLevel,
    SubTaskConfig,
    pacing_for,
    validate_subtask,
)
from .registry import (
    get_collector,
    get_collector_impl,
    list_collectors,
    register,
    register_impl,
)

__all__ = [
    "PACING",
    "Collector",
    "CollectorSpec",
    "FetchTarget",
    "CollectorType",
    "PacingProfile",
    "PaginationKind",
    "RiskLevel",
    "SubTaskConfig",
    "get_collector",
    "get_collector_impl",
    "list_collectors",
    "pacing_for",
    "register",
    "register_impl",
    "validate_subtask",
]
