"""DeepSeek ASR 客户端：成功/空文本/错误分类/Retry-After/脱敏/网络异常。"""

import httpx
import pytest

from app.modules.decision.transcription.deepseek import (
    MAX_AUDIO_BYTES,
    DeepSeekAsrError,
    transcribe_audio,
)

pytestmark = pytest.mark.asyncio
KEY = "test-secret-key"


def _transport(status: int = 200, payload=None, headers: dict | None = None, raise_exc=None):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == f"Bearer {KEY}"
        if raise_exc is not None:
            raise raise_exc
        return httpx.Response(status, json=payload, headers=headers)

    return httpx.MockTransport(handler)


async def test_success_returns_text_and_duration() -> None:
    text, duration_ms = await transcribe_audio(
        KEY, b"RIFF-audio", transport=_transport(
            200, {"text": " 你好世界 ", "duration_ms": 1234}
        )
    )
    assert text == "你好世界" and duration_ms == 1234


async def test_error_kinds_mapping() -> None:
    cases = [
        (401, {}, "credential_invalid", False),
        (402, {"message": "no balance"}, "quota_insufficient", False),
        (429, {}, "rate_limited", True),
        (500, {"error": {"message": "busy"}}, "provider_temporary_error", True),
        (400, {"message": "bad"}, "http_error", False),
    ]
    for status, payload, kind, retryable in cases:
        with pytest.raises(DeepSeekAsrError) as caught:
            await transcribe_audio(KEY, b"x", transport=_transport(status, payload))
        err = caught.value
        assert err.failure_kind == kind and err.retryable is retryable
        assert err.http_status == status


async def test_retry_after_and_empty_text() -> None:
    with pytest.raises(DeepSeekAsrError) as caught:
        await transcribe_audio(
            KEY, b"x", transport=_transport(429, {}, headers={"Retry-After": "30"})
        )
    assert caught.value.retry_after_seconds == 30.0

    with pytest.raises(DeepSeekAsrError) as empty:
        await transcribe_audio(KEY, b"x", transport=_transport(200, {"text": "  "}))
    assert empty.value.failure_kind == "empty_text"


async def test_key_is_redacted_and_network_error_retryable() -> None:
    with pytest.raises(DeepSeekAsrError) as caught:
        await transcribe_audio(
            KEY, b"x", transport=_transport(500, {"message": f"bad key {KEY}"})
        )
    assert KEY not in caught.value.error_detail and "[redacted]" in caught.value.error_detail

    with pytest.raises(DeepSeekAsrError) as net:
        await transcribe_audio(
            KEY, b"x", transport=_transport(raise_exc=httpx.ConnectError("boom"))
        )
    assert net.value.retryable is True and net.value.failure_kind == "provider_temporary_error"


async def test_missing_key_and_oversize() -> None:
    with pytest.raises(DeepSeekAsrError) as caught:
        await transcribe_audio("", b"x")
    assert caught.value.failure_kind == "credential_invalid"

    with pytest.raises(DeepSeekAsrError) as big:
        await transcribe_audio(KEY, b"x" * (MAX_AUDIO_BYTES + 1))
    assert big.value.failure_kind == "file_too_large"
