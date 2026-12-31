"""C12 发布稳定性：N 次运行的条目身份集合交叠（voc evaluate_stability 思路）。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

STABILITY_THRESHOLD = 0.95


def evaluate_stability(
    runs: Sequence[set[str]], *, threshold: float = STABILITY_THRESHOLD
) -> dict[str, Any]:
    """相邻两次运行的身份集合 Jaccard 交叠；全部 ≥ threshold 才算稳定。"""
    if len(runs) < 2:
        raise ValueError("至少需要两次运行")
    overlaps: list[float] = []
    for before, after in zip(runs, runs[1:], strict=False):
        union = before | after
        overlaps.append(1.0 if not union else len(before & after) / len(union))
    return {
        "stable": all(ratio >= threshold for ratio in overlaps),
        "overlaps": overlaps,
        "threshold": threshold,
        "runs": len(runs),
    }
