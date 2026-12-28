"""采集器能力声明入口。"""

from .base import (
    PACING,
    TARGET_KIND_LABELS,
    Collector,
    CollectorSpec,
    CollectorType,
    FetchTarget,
    PacingProfile,
    PaginationKind,
    RiskLevel,
    SubTaskConfig,
    TargetKind,
    pacing_for,
    validate_subtask,
)
from .builders import ParamDraft, get_param_builder
from .registry import (
    get_collector,
    get_collector_impl,
    list_collectors,
    register,
    register_impl,
    target_kind_options,
)

__all__ = [
    "PACING",
    "TARGET_KIND_LABELS",
    "Collector",
    "CollectorSpec",
    "FetchTarget",
    "CollectorType",
    "PacingProfile",
    "PaginationKind",
    "ParamDraft",
    "RiskLevel",
    "SubTaskConfig",
    "TargetKind",
    "get_collector",
    "get_collector_impl",
    "get_param_builder",
    "list_collectors",
    "pacing_for",
    "register",
    "register_impl",
    "target_kind_options",
    "validate_subtask",
]
