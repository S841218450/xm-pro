"""转写状态机：迁移、退避、stalled、结果折算。"""

from datetime import UTC, datetime, timedelta

from app.modules.decision.transcription.contract import TranscriptionResult
from app.modules.decision.transcription.state import (
    STALL_TIMEOUT_SECONDS,
    apply_transcript_patch,
    can_transition,
    is_stalled,
    retry_delay_seconds,
    should_retry,
    transcript_patch,
)

NOW = datetime(2026, 12, 31, tzinfo=UTC)


def test_transitions_cover_s1_5_lifecycle() -> None:
    assert can_transition("not_applicable", "pending")
    assert can_transition("pending", "running") and can_transition("running", "success")
    assert can_transition("running", "stalled") and can_transition("stalled", "pending")
    assert can_transition("failed", "pending") and can_transition("success", "pending") is False
    assert can_transition("bogus", "pending") is False


def test_retry_backoff_exponential_cap_and_jitter() -> None:
    assert retry_delay_seconds(1, rng=lambda: 0.5) == 1.0
    assert retry_delay_seconds(2, rng=lambda: 0.5) == 2.0
    assert retry_delay_seconds(7, rng=lambda: 0.5) == 60.0
    assert retry_delay_seconds(1, rng=lambda: 0.0) == 0.9
    assert retry_delay_seconds(1, rng=lambda: 1.0) == 1.1
    assert should_retry(2, 3) is True and should_retry(3, 3) is False


def test_stalled_only_when_heartbeat_too_old() -> None:
    assert is_stalled(NOW, NOW - timedelta(seconds=STALL_TIMEOUT_SECONDS + 1))
    assert is_stalled(NOW, NOW - timedelta(seconds=STALL_TIMEOUT_SECONDS)) is False
    assert is_stalled(NOW, None) is False


def test_success_patch_writes_text_and_provenance() -> None:
    result = TranscriptionResult(
        text=" 转写全文 ", status="success", source="asr", model="deepseek-asr"
    )
    patch = transcript_patch(result, now=NOW)
    assert patch["transcript_state"] == "success"
    assert patch["transcript_text"] == " 转写全文 " and patch["transcript_source"] == "asr"
    assert patch["transcript_model"] == "deepseek-asr" and patch["transcript_at"] == NOW


def test_empty_or_failed_result_does_not_write_text() -> None:
    assert transcript_patch(
        TranscriptionResult(text="", status="success"), now=NOW
    ) == {"transcript_state": "failed"}
    assert transcript_patch(
        TranscriptionResult(text="半截", status="failed"), now=NOW
    ) == {"transcript_state": "failed"}


def test_apply_patch_sets_orm_fields() -> None:
    class _Item:
        transcript_state = "pending"
        transcript_text = None
        transcript_source = None
        transcript_model = None
        transcript_at = None

    item = _Item()
    apply_transcript_patch(item, {"transcript_state": "failed"})
    assert item.transcript_state == "failed"
