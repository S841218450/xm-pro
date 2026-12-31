"""转写 job 状态机核心（voc 12-28 S1.5 / S-B 裁剪）。

纯函数：状态迁移表、1s 起指数退避（封顶 60s、±10% 抖动）、2h 心跳超时判 stalled、
结果回写 `collect_base_item` 的最小字段。DB 查询/队列操作留在 service/worker。
"""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from .contract import TranscriptionResult
from .states import (
    TRANSCRIPT_FAILED,
    TRANSCRIPT_NOT_APPLICABLE,
    TRANSCRIPT_PENDING,
    TRANSCRIPT_RUNNING,
    TRANSCRIPT_STALLED,
    TRANSCRIPT_SUCCESS,
)

BACKOFF_BASE_SECONDS = 1.0
BACKOFF_CAP_SECONDS = 60.0
BACKOFF_JITTER_RATIO = 0.10
STALL_TIMEOUT_SECONDS = 7200

TRANSITIONS: dict[str, frozenset[str]] = {
    TRANSCRIPT_NOT_APPLICABLE: frozenset({TRANSCRIPT_PENDING}),
    TRANSCRIPT_PENDING: frozenset(
        {TRANSCRIPT_RUNNING, TRANSCRIPT_FAILED, TRANSCRIPT_STALLED}
    ),
    TRANSCRIPT_RUNNING: frozenset(
        {TRANSCRIPT_SUCCESS, TRANSCRIPT_FAILED, TRANSCRIPT_PENDING, TRANSCRIPT_STALLED}
    ),
    TRANSCRIPT_STALLED: frozenset({TRANSCRIPT_PENDING, TRANSCRIPT_FAILED}),
    TRANSCRIPT_FAILED: frozenset({TRANSCRIPT_PENDING}),
    TRANSCRIPT_SUCCESS: frozenset(),
}


def can_transition(current: str, nxt: str) -> bool:
    """状态迁移是否合法（unknown 状态一律 False）。"""
    return nxt in TRANSITIONS.get(current, frozenset())


def retry_delay_seconds(
    attempt: int, *, rng: Callable[[], float] = random.random
) -> float:
    """第 `attempt` 次失败后的退避秒：1s·2^(n-1) 封顶 60s，±10% 抖动。"""
    exponent = max(0, int(attempt) - 1)
    delay = min(BACKOFF_CAP_SECONDS, BACKOFF_BASE_SECONDS * (2**exponent))
    jitter = delay * BACKOFF_JITTER_RATIO * (2.0 * float(rng()) - 1.0)
    return float(max(0.0, delay + jitter))


def should_retry(attempts: int, max_attempts: int) -> bool:
    """已达 max_attempts 不再重试（1-based 计数）。"""
    return attempts < max(1, int(max_attempts))


def is_stalled(
    now: datetime,
    heartbeat_at: datetime | None,
    *,
    timeout_seconds: int = STALL_TIMEOUT_SECONDS,
) -> bool:
    """超过 timeout（默认 7200s）无心跳判 stalled；无心跳时间不推断。"""
    if heartbeat_at is None:
        return False
    return now - heartbeat_at > timedelta(seconds=timeout_seconds)


def transcript_patch(result: TranscriptionResult, *, now: datetime) -> dict[str, Any]:
    """把转写结果折算成 collect_base_item 的最小字段更新。

    只有 `status=success` 且 text 非空才写正文/来源/模型/时间；
    其余一律落 failed，不写不完整文本。
    """
    text = result.text.strip()
    if result.status == TRANSCRIPT_SUCCESS and text:
        return {
            "transcript_state": TRANSCRIPT_SUCCESS,
            "transcript_text": result.text,
            "transcript_source": result.source or None,
            "transcript_model": result.model or None,
            "transcript_at": now,
        }
    return {"transcript_state": TRANSCRIPT_FAILED}


def apply_transcript_patch(item: Any, patch: dict[str, Any]) -> None:
    """把 transcript_patch 结果写回 ORM 行（统计/序列化由上层 flush）。"""
    for key, value in patch.items():
        setattr(item, key, value)
