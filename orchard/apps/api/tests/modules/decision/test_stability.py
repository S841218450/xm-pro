"""C12 发布稳定性：身份集合交叠判定。"""

import pytest

from app.modules.decision.validation import evaluate_stability


def test_identical_runs_are_stable() -> None:
    result = evaluate_stability([{"a", "b", "c"}, {"a", "b", "c"}])
    assert result["stable"] is True and result["overlaps"] == [1.0]


def test_partial_overlap_below_threshold() -> None:
    result = evaluate_stability([{"a", "b", "c", "d"}, {"a", "b", "x", "y"}])
    assert result["overlaps"] == [pytest.approx(1 / 3, abs=1e-3)]
    assert result["stable"] is False


def test_needs_two_runs() -> None:
    with pytest.raises(ValueError):
        evaluate_stability([{"a"}])
