"""转写契约：job 归一、请求白名单、稳定指纹、适配器注册、结果还原。"""

from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

import pytest

from app.modules.decision.transcription.contract import (
    MODE_DISABLED,
    MODE_SUBTITLE_THEN_ASR,
    SubmitReceipt,
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
    UnsupportedVideoPlatformError,
    build_transcription_fingerprint,
    canonical_platform_key,
    normalize_transcription_request,
    register_adapter,
    resolve_adapter,
)


def test_job_normalizes_platform_and_copies_mappings() -> None:
    job = TranscriptionJob(
        platform="BILIBILI", video_id=" BV1xx ", source_url=" https://b/ ",
        snapshot={"title": "x"}, request={"mode": "subtitle_then_asr"}, max_attempts=-1,
    )
    assert job.platform == "bilibili" and job.video_id == "BV1xx"
    assert job.source_url == "https://b/" and job.max_attempts == 1
    assert job.snapshot == {"title": "x"} and job.request == {"mode": "subtitle_then_asr"}
    assert canonical_platform_key("BILIBILI") == "bilibili"


def test_normalize_request_strips_credentials_and_unknown_keys() -> None:
    cleaned = normalize_transcription_request(
        {"mode": "subtitle_then_asr", "asr_model": "small", "_runtime_credentials": "x",
         "cookie": "SESSDATA=secret", "chunk_seconds": 100}
    )
    assert cleaned == {"mode": "subtitle_then_asr", "asr_model": "small", "chunk_seconds": 100}


def test_fingerprint_stable_and_changes_with_parameters() -> None:
    base = build_transcription_fingerprint(
        {"chunk_seconds": 100, "chunk_overlap_seconds": 2, "asr_model": "tiny"},
        mode=MODE_SUBTITLE_THEN_ASR, version="test-async-v1",
    )
    assert base == "test-async-v1:mode=subtitle_then_asr:asr=tiny:chunk=100:overlap=2"
    assert base == build_transcription_fingerprint(
        {"chunk_seconds": 100, "chunk_overlap_seconds": 2, "asr_model": "tiny"},
        mode=MODE_SUBTITLE_THEN_ASR, version="test-async-v1",
    )
    assert base != build_transcription_fingerprint(
        {"chunk_seconds": 60, "chunk_overlap_seconds": 2},
        mode=MODE_SUBTITLE_THEN_ASR, version="test-async-v1",
    )
    assert "mode=disabled" in build_transcription_fingerprint({}, mode="", version="v")
    assert "asr=tiny" in build_transcription_fingerprint(
        {}, mode=MODE_DISABLED, version="v"
    )


def test_result_from_mapping_keeps_segments_and_falls_back() -> None:
    result = TranscriptionResult.from_mapping(
        {"text": "全文", "segments": [{"start": 0, "end": 1, "text": "句"}],
         "source": "asr", "status": "success", "model": "deepseek-asr"}
    )
    assert result.text == "全文"
    assert result.segments == [{"start": 0, "end": 1, "text": "句"}]
    assert result.source == "asr" and result.status == "success"
    assert TranscriptionResult.from_mapping(None).status == "failed"


class _Adapter:
    platforms: ClassVar[tuple[str, ...]] = ("bilibili",)

    def build_fingerprint(self, job: TranscriptionJob) -> str:
        return "fp"

    def validate_job(self, job: TranscriptionJob) -> TranscriptionResult | None:
        return None

    def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt:
        return SubtitleAttempt()

    def prepare_audio(self, job: TranscriptionJob, work_dir: Path) -> Mapping[str, object] | None:
        return None

    def build_record(self, job: TranscriptionJob, result: TranscriptionResult) -> dict | None:
        return None


def test_adapter_registry_and_missing_platform() -> None:
    adapter = _Adapter()
    register_adapter(adapter)  # type: ignore[arg-type]
    assert resolve_adapter("bili") is adapter
    with pytest.raises(UnsupportedVideoPlatformError):
        resolve_adapter("youtube")


def test_submit_receipt_defaults_disabled() -> None:
    receipt = SubmitReceipt()
    assert receipt.status == "disabled" and receipt.retryable is False
