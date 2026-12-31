"""视频转写适配器契约（裁自 voc 12-25 收口：平台只提供差异）。

xm-pro 只接 B 站自建采集器：TranscriptionJob / TranscriptionResult /
SubtitleAttempt / SubmitReceipt + 请求白名单 + 稳定指纹 + adapter 注册。
本模块只放平台无关领域类型，不含引擎、队列、字幕实现。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Protocol

MODE_DISABLED = "disabled"
MODE_SUBTITLE_ONLY = "subtitle_only"
MODE_SUBTITLE_THEN_ASR = "subtitle_then_asr"
TRANSCRIPTION_MODES = (MODE_DISABLED, MODE_SUBTITLE_ONLY, MODE_SUBTITLE_THEN_ASR)

# 平台别名表由 adapter.register_adapter 注入（通用层不认识具体平台）。
PLATFORM_ALIASES: dict[str, str] = {}

# 转写请求参数白名单；cookie/credential/profile 等一律不落 job。
REQUEST_WHITELIST = frozenset({
    "mode",
    "asr_model",
    "timeout_seconds",
    "max_duration_seconds",
    "languages",
    "local_model",
    "local_timeout_seconds",
    "chunk_seconds",
    "chunk_overlap_seconds",
    "chunk_timeout_seconds",
    "max_retries",
    "retry_backoff_seconds",
    "retry_backoff_max_seconds",
    "cooldown_seconds",
    "max_inflight_chunks_per_video",
    "silence_snap",
    "silence_snap_enabled",
})

DEFAULT_CHUNK_SECONDS = 100
DEFAULT_OVERLAP_SECONDS = 2.0


def canonical_platform_key(platform: str) -> str:
    """平台键归一：大小写/空白 + adapter 注册的别名表。"""
    raw = str(platform or "").strip().lower().replace("-", "_").replace(" ", "_")
    return PLATFORM_ALIASES.get(raw, raw)


def normalize_transcription_request(options: Mapping[str, Any] | None) -> dict[str, Any]:
    """只保留白名单键；`_runtime_credentials`、cookie 等一律剥除。"""
    return {
        str(key): value
        for key, value in (options or {}).items()
        if str(key) in REQUEST_WHITELIST
    }


def effective_chunk_seconds(request: Mapping[str, Any]) -> int:
    raw = request.get("chunk_seconds")
    try:
        return max(30, min(115, int(raw))) if raw not in (None, "") else DEFAULT_CHUNK_SECONDS
    except (TypeError, ValueError):
        return DEFAULT_CHUNK_SECONDS


def build_transcription_fingerprint(
    request: Mapping[str, Any] | None, *, mode: str, version: str
) -> str:
    """稳定指纹：版本+mode+asr 模型+片长+重叠（参数一变即新 job）。"""
    source = request or {}
    chunk = effective_chunk_seconds(source)
    raw_overlap = source.get("chunk_overlap_seconds")
    try:
        overlap = float(raw_overlap) if raw_overlap not in (None, "") else DEFAULT_OVERLAP_SECONDS
    except (TypeError, ValueError):
        overlap = DEFAULT_OVERLAP_SECONDS
    asr_model = str(source.get("asr_model") or "tiny").strip() or "tiny"
    mode_key = str(mode or "").strip().lower() or MODE_DISABLED
    return (
        f"{version}:mode={mode_key}:asr={asr_model}"
        f":chunk={chunk}:overlap={overlap:g}"
    )


@dataclass
class TranscriptionResult:
    """转写结果：全文、分段、来源、语言、状态与错误。"""

    text: str = ""
    segments: list[dict[str, float | str]] = field(default_factory=list)
    source: str = ""
    language: str = ""
    status: str = "failed"
    model: str = ""
    error: str = ""

    @classmethod
    def from_mapping(cls, value: Any) -> TranscriptionResult:
        """由持久化 dict 还原；非映射按空失败结果处理。"""
        if isinstance(value, cls):
            return value
        if not isinstance(value, Mapping):
            return cls()
        segments = [
            dict(segment)
            for segment in (value.get("segments") or [])
            if isinstance(segment, Mapping)
        ]
        return cls(
            text=str(value.get("text") or ""),
            segments=segments,
            source=str(value.get("source") or ""),
            language=str(value.get("language") or ""),
            status=str(value.get("status") or "failed"),
            model=str(value.get("model") or ""),
            error=str(value.get("error") or ""),
        )


@dataclass
class SubtitleAttempt:
    """字幕尝试：成功时 result 有值；terminal 为不可继续的错误结果。"""

    result: TranscriptionResult | None = None
    error: str = ""
    terminal: TranscriptionResult | None = None


@dataclass(frozen=True)
class TranscriptionJob:
    """一条异步转写 job 的领域输入。"""

    platform: str
    video_id: str
    source_url: str = ""
    snapshot: Mapping[str, Any] = field(default_factory=dict)
    request: Mapping[str, Any] = field(default_factory=dict)
    task_id: str = ""
    run_id: str = ""
    credential_ref: str = ""
    max_attempts: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "platform", canonical_platform_key(self.platform))
        object.__setattr__(self, "video_id", str(self.video_id or "").strip())
        object.__setattr__(self, "source_url", str(self.source_url or "").strip())
        object.__setattr__(self, "snapshot", dict(self.snapshot or {}))
        object.__setattr__(self, "request", dict(self.request or {}))
        object.__setattr__(self, "max_attempts", max(1, int(self.max_attempts or 3)))


@dataclass(frozen=True)
class SubmitReceipt:
    """submit(job) 的返回：只描述受理结果，不向采集回调抛异常。"""

    status: str = "disabled"  # disabled / skipped / queued / reused / error
    job_id: str = ""
    action: str = ""  # new_job / reuse_active_job / reuse_success_job / retry_existing
    error: str = ""
    retryable: bool = False


class UnsupportedVideoPlatformError(LookupError):
    """未注册 adapter 的平台（确定性失败，不重试）。"""


class VideoTranscriptionAdapter(Protocol):
    """平台适配器协议（xm-pro 精简版）。"""

    platforms: ClassVar[tuple[str, ...]]

    def build_fingerprint(self, job: TranscriptionJob) -> str: ...

    def video_id_from_source(self, source_url: str) -> str: ...

    def validate_job(self, job: TranscriptionJob) -> TranscriptionResult | None: ...

    async def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt: ...

    async def prepare_audio(self, job: TranscriptionJob, work_dir: Path) -> Any | None: ...

    async def build_record(
        self, job: TranscriptionJob, result: TranscriptionResult
    ) -> dict[str, Any] | None: ...


_ADAPTERS: dict[str, VideoTranscriptionAdapter] = {}


def register_adapter(adapter: VideoTranscriptionAdapter) -> None:
    """按 adapter 声明的 canonical 平台键注册，并把其别名写进别名表。"""
    canonical = canonical_platform_key(adapter.platforms[0])
    for key in adapter.platforms:
        _ADAPTERS[canonical_platform_key(key)] = adapter
    for alias in getattr(adapter, "platform_aliases", ()):
        PLATFORM_ALIASES[str(alias).lower()] = canonical
    for key in adapter.platforms:
        PLATFORM_ALIASES[str(key).lower()] = canonical


def resolve_adapter(platform: str) -> VideoTranscriptionAdapter:
    """按平台键取 adapter；未注册抛 UnsupportedVideoPlatformError。"""
    key = canonical_platform_key(platform)
    try:
        return _ADAPTERS[key]
    except KeyError as exc:
        raise UnsupportedVideoPlatformError(f"未注册转写适配器：{platform!r}") from exc


def iter_adapters() -> tuple[VideoTranscriptionAdapter, ...]:
    """已注册 adapter 集合（去重；按平台规则识别 source_url 用）。"""
    unique: dict[int, VideoTranscriptionAdapter] = {}
    for adapter in _ADAPTERS.values():
        unique[id(adapter)] = adapter
    return tuple(unique.values())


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
    "build_transcription_fingerprint",
    "canonical_platform_key",
    "normalize_transcription_request",
    "iter_adapters",
    "register_adapter",
    "resolve_adapter",
]
