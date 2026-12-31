"""adaptive 熔断：连续 transient；窗口错误率；30s 探针；2 次成功恢复。"""

from app.modules.decision.transcription.adaptive import AdaptiveCircuit


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_three_transient_failures_degrade_then_probe_and_recover() -> None:
    clock = _Clock()
    c = AdaptiveCircuit(clock=clock)
    assert c.allow_deepseek() is True
    for _ in range(3):
        c.record_failure(transient=True)
    assert c.degraded is True and c.allow_deepseek() is False

    clock.now = 31.0
    assert c.allow_deepseek() is True  # 探针
    c.record_success()
    assert c.degraded is True  # 一次成功还不够
    c.record_success()
    assert c.degraded is False and c.allow_deepseek() is True


def test_window_error_rate_triggers_degradation() -> None:
    clock = _Clock()
    c = AdaptiveCircuit(clock=clock)
    for _ in range(8):
        c.record_success()
    for _ in range(2):
        c.record_failure(transient=True)
    # 8 成功 + 2 失败 = 20% 错误率（≥10 样本）
    assert c.degraded is True


def test_non_transient_failures_do_not_count_as_consecutive() -> None:
    c = AdaptiveCircuit(clock=lambda: 0.0)
    for _ in range(5):
        c.record_failure(transient=False)
    assert c.degraded is False
