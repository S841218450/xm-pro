"""ASR 二期转写域（契约 / 状态）。

当前落 `collect_base_item` 的最小转写字段、状态常量与适配器契约；音频/字幕/引擎后续接入。
"""

from .contract import (
    MODE_DISABLED,
    MODE_SUBTITLE_ONLY,
    MODE_SUBTITLE_THEN_ASR,
    REQUEST_WHITELIST,
    SubmitReceipt,
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
    UnsupportedVideoPlatformError,
    VideoTranscriptionAdapter,
    build_transcription_fingerprint,
    canonical_platform_key,
    normalize_transcription_request,
    register_adapter,
    resolve_adapter,
)
from .states import (
    TRANSCRIPT_FAILED,
    TRANSCRIPT_NOT_APPLICABLE,
    TRANSCRIPT_PENDING,
    TRANSCRIPT_RUNNING,
    TRANSCRIPT_STALLED,
    TRANSCRIPT_STATES,
    TRANSCRIPT_SUCCESS,
    TRANSCRIPT_TERMINAL,
)

__all__ = [
    "MODE_DISABLED",
    "MODE_SUBTITLE_ONLY",
    "MODE_SUBTITLE_THEN_ASR",
    "REQUEST_WHITELIST",
    "SubtitleAttempt",
    "SubmitReceipt",
    "TranscriptionJob",
    "TranscriptionResult",
    "UnsupportedVideoPlatformError",
    "VideoTranscriptionAdapter",
    "TRANSCRIPT_FAILED",
    "TRANSCRIPT_NOT_APPLICABLE",
    "TRANSCRIPT_PENDING",
    "TRANSCRIPT_RUNNING",
    "TRANSCRIPT_STALLED",
    "TRANSCRIPT_STATES",
    "TRANSCRIPT_SUCCESS",
    "TRANSCRIPT_TERMINAL",
    "build_transcription_fingerprint",
    "canonical_platform_key",
    "normalize_transcription_request",
    "register_adapter",
    "resolve_adapter",
]
