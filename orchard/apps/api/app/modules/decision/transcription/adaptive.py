"""DeepSeek → 本地降级的 adaptive 熔断（voc S-C 口径）。

连续 3 次 transient 或 300s 窗错误率 ≥20%（≥10 样本）→ local_degraded；
降级后每 30s 最多一次探针，连续 2 次成功恢复 API。
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable


class AdaptiveCircuit:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        window_seconds: float = 300.0,
        min_samples: int = 10,
        error_rate: float = 0.2,
        consecutive_failures: int = 3,
        probe_interval_seconds: float = 30.0,
        recover_successes: int = 2,
    ) -> None:
        self._clock = clock
        self._window = window_seconds
        self._min_samples = min_samples
        self._error_rate = error_rate
        self._consecutive_limit = consecutive_failures
        self._probe_interval = probe_interval_seconds
        self._recover_successes = recover_successes
        self._events: deque[tuple[float, bool]] = deque()
        self._consecutive_failures = 0
        self._last_probe: float | None = None
        self._probe_successes = 0
        self.degraded = False

    def _prune(self, now: float) -> None:
        while self._events and self._events[0][0] < now - self._window:
            self._events.popleft()

    def allow_deepseek(self) -> bool:
        """降级中：到探针间隔才允许一次 DeepSeek 探针。"""
        if not self.degraded:
            return True
        now = self._clock()
        if self._last_probe is not None and now - self._last_probe < self._probe_interval:
            return False
        self._last_probe = now
        return True

    def record_success(self) -> None:
        now = self._clock()
        self._events.append((now, True))
        self._consecutive_failures = 0
        if self.degraded:
            self._probe_successes += 1
            if self._probe_successes >= self._recover_successes:
                self.degraded = False
                self._probe_successes = 0
                self._events.clear()
        self._prune(now)

    def record_failure(self, *, transient: bool = True) -> None:
        now = self._clock()
        if transient:
            self._events.append((now, False))
            self._consecutive_failures += 1
        if self.degraded:
            self._probe_successes = 0
            if transient:
                self._last_probe = now
            return
        self._prune(now)
        if self._consecutive_failures >= self._consecutive_limit:
            self._degrade(now)
            return
        total = len(self._events)
        errors = sum(1 for _, ok in self._events if not ok)
        if total >= self._min_samples and errors / total >= self._error_rate:
            self._degrade(now)

    def _degrade(self, now: float) -> None:
        self.degraded = True
        self._probe_successes = 0
        self._last_probe = now
