"""采集器能力声明入口。"""

from .base import (
    PACING,
    CollectorSpec,
    CollectorType,
    PacingProfile,
    PaginationKind,
    RiskLevel,
    SubTaskConfig,
    pacing_for,
    validate_subtask,
)
from .registry import get_collector, list_collectors, register

__all__ = [
    "PACING",
    "CollectorSpec",
    "CollectorType",
    "PacingProfile",
    "PaginationKind",
    "RiskLevel",
    "SubTaskConfig",
    "get_collector",
    "list_collectors",
    "pacing_for",
    "register",
    "validate_subtask",
]
