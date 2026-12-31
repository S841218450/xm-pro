"""DeepSeek ASR 客户端：单段 ≤8MiB 上传，错误分类/可重试判定与脱敏。

重试、退避、片级缓存由上层负责；本模块只发一次请求（httpx 自动重试禁用）。
"""

from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_API_BASE_URL = "https://api.deepseek.com"
ASR_PATH = "/v1/tools/asr"
DEFAULT_CONNECT_TIMEOUT = 5.0
DEFAULT_READ_TIMEOUT = 120.0
MAX_AUDIO_BYTES = 8 * 1024 * 1024
RETRYABLE_KINDS = frozenset({"rate_limited", "provider_temporary_error"})
RETRYABLE_STATUSES = frozenset({408, 500, 502, 503, 504})
_ERROR_DETAIL_LIMIT = 300


class DeepSeekAsrError(RuntimeError):
    """DeepSeek 调用失败：只带分类/状态/脱敏摘要，不携带 Key。"""

    def __init__(
        self,
        message: str,
        *,
        failure_kind: str = "provider_error",
        http_status: int = 0,
        retryable: bool = False,
        retry_after_seconds: float = 0.0,
        error_detail: str = "",
    ) -> None:
        super().__init__(message)
        self.failure_kind = failure_kind
        self.http_status = int(http_status or 0)
        self.retryable = bool(retryable)
        self.retry_after_seconds = max(0.0, float(retry_after_seconds or 0.0))
        self.error_detail = str(error_detail or "")[:_ERROR_DETAIL_LIMIT]


def api_base_url() -> str:
    """官方 base；ORCHARD_DEEPSEEK_API_BASE_URL 仅用于测试/内网转发。"""
    raw = (
        str(os.getenv("ORCHARD_DEEPSEEK_API_BASE_URL") or DEFAULT_API_BASE_URL)
        .strip()
        .rstrip("/")
    )
    return raw[:-3].rstrip("/") if raw.endswith("/v1") else raw


def _redact(text: str, secret: str) -> str:
    value = str(text or "")
    if secret:
        value = value.replace(secret, "[redacted]")
    return value[:_ERROR_DETAIL_LIMIT]


def _retry_after(response: httpx.Response) -> float:
    raw = response.headers.get("Retry-After")
    if not raw:
        return 0.0
    try:
        return max(0.0, min(600.0, float(str(raw).strip())))
    except (TypeError, ValueError):
        return 0.0


def _failure_from_response(response: httpx.Response, secret: str) -> DeepSeekAsrError:
    status = int(response.status_code)
    message = ""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            message = str(err.get("message") or err.get("code") or "")
        message = message or str(payload.get("message") or "")
    message = _redact(message or response.text or f"HTTP {status}", secret).strip()

    if status == 401:
        kind = "credential_invalid"
    elif status == 402:
        kind = "quota_insufficient"
    elif status == 429:
        kind = "rate_limited"
    elif status in RETRYABLE_STATUSES or status >= 500:
        kind = "provider_temporary_error"
    else:
        kind = "http_error"
    return DeepSeekAsrError(
        f"HTTP {status}: {message}" if status else message,
        failure_kind=kind,
        http_status=status,
        retryable=kind in RETRYABLE_KINDS or status in RETRYABLE_STATUSES,
        retry_after_seconds=_retry_after(response) if status in (429, 503) else 0.0,
        error_detail=message,
    )


async def transcribe_audio(
    api_key: str,
    audio_bytes: bytes,
    *,
    filename: str = "chunk.wav",
    timeout_seconds: float = DEFAULT_READ_TIMEOUT,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, int]:
    """上传一段 ≤8MiB/≤120s 的音频，返回 (text, duration_ms)。"""
    key = str(api_key or "").strip()
    if not key:
        raise DeepSeekAsrError("DeepSeek API key is missing", failure_kind="credential_invalid")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise DeepSeekAsrError(
            f"audio chunk exceeds {MAX_AUDIO_BYTES} bytes", failure_kind="file_too_large"
        )
    timeout = httpx.Timeout(DEFAULT_READ_TIMEOUT if timeout_seconds is None else timeout_seconds,
                            connect=DEFAULT_CONNECT_TIMEOUT)
    try:
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            response = await client.post(
                f"{api_base_url()}{ASR_PATH}",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (filename, audio_bytes, "audio/wav")},
            )
    except httpx.HTTPError as exc:
        raise DeepSeekAsrError(
            f"DeepSeek ASR network error: {type(exc).__name__}",
            failure_kind="provider_temporary_error",
            retryable=True,
            error_detail=_redact(f"{type(exc).__name__}: {exc}", key),
        ) from exc

    if response.status_code < 200 or response.status_code >= 300:
        raise _failure_from_response(response, key)
    try:
        payload: Any = response.json()
    except ValueError as exc:
        raise DeepSeekAsrError(
            "DeepSeek ASR returned a non-JSON response",
            failure_kind="http_error",
            http_status=response.status_code,
        ) from exc
    if not isinstance(payload, dict):
        raise DeepSeekAsrError(
            "DeepSeek ASR returned an unexpected payload",
            failure_kind="http_error",
            http_status=response.status_code,
        )
    text = str(payload.get("text") or "").strip()
    if not text:
        raise DeepSeekAsrError(
            "DeepSeek ASR returned empty text",
            failure_kind="empty_text",
            http_status=response.status_code,
        )
    try:
        duration_ms = max(0, int(payload.get("duration_ms") or 0))
    except (TypeError, ValueError):
        duration_ms = 0
    return text, duration_ms
