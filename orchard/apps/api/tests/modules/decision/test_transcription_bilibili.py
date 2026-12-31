"""B 站字幕 adapter：wbi/v2 取字幕、选轨、归属与时长门禁、字幕解析。"""

import json

import pytest

from app.modules.decision.transcription.adapters.bilibili import (
    BilibiliTranscriptionAdapter,
    ai_subtitle_origin_mismatch,
    parse_subtitle_payload,
    select_subtitle_track,
    subtitle_integrity_error,
)
from app.modules.decision.transcription.contract import TranscriptionJob, TranscriptionResult

pytestmark = pytest.mark.asyncio

GOOD_URL = "//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/12345999abcdef.json"
NAV = {"code": -101, "data": {"wbi_img": {
    "img_url": "https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad942db6b16a6.png",
    "sub_url": "https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6defe5e8c6e4b99.png",
}}}
VIEW = {"code": 0, "data": {"aid": 12345, "cid": 999, "duration": 10, "title": "t"}}
PLAYER = {"code": 0, "data": {"subtitle": {"subtitles": [
    {"id": 1, "lan": "zh-CN", "type": 1, "subtitle_url": GOOD_URL},
]}}}
SUB = {"body": [{"from": 0, "to": 2, "content": "你好"}, {"from": 2, "to": 5, "content": "世界"}]}


class _Fetcher:
    def __init__(self) -> None:
        self.urls: list[str] = []

    async def fetch(self, target):  # noqa: ANN001
        self.urls.append(target.url)
        url = target.url
        if "web-interface/view" in url:
            return json.dumps(VIEW)
        if "web-interface/nav" in url:
            return json.dumps(NAV)
        if "player/wbi/v2" in url:
            return json.dumps(PLAYER)
        if "aisubtitle" in url:
            return json.dumps(SUB)
        raise AssertionError(f"unexpected {url}")


def _job() -> TranscriptionJob:
    return TranscriptionJob(
        platform="bilibili", video_id="BV1abcdefghi", request={"mode": "subtitle_then_asr"}
    )


async def test_fetch_subtitles_uses_wbi_signed_player() -> None:
    fetcher = _Fetcher()
    adapter = BilibiliTranscriptionAdapter(fetcher=fetcher)

    attempt = await adapter.fetch_subtitles(_job())

    assert attempt.result is not None and attempt.error == ""
    assert attempt.result.text == "你好 世界" and attempt.result.source == "subtitle"
    assert attempt.result.language == "zh-CN"
    player_calls = [url for url in fetcher.urls if "player/wbi/v2" in url]
    assert player_calls and "w_rid=" in player_calls[0] and "wts=" in player_calls[0]


async def test_foreign_origin_ai_track_is_rejected() -> None:
    bad = "//aisubtitle.hdslb.com/bfs/ai_subtitle/prod/99999999abc.json"
    fetcher = _Fetcher()

    async def _bad_fetch(target):  # noqa: ANN001
        if "player/wbi/v2" in target.url:
            return json.dumps({"code": 0, "data": {"subtitle": {"subtitles": [
                {"id": 1, "lan": "zh-CN", "type": 1, "subtitle_url": bad},
            ]}}})
        return await _Fetcher.fetch(fetcher, target)

    fetcher.fetch = _bad_fetch  # type: ignore[method-assign]
    adapter = BilibiliTranscriptionAdapter(fetcher=fetcher)
    attempt = await adapter.fetch_subtitles(_job())
    assert attempt.result is None and "origin_mismatch" in attempt.error


def test_cc_preferred_over_ai_and_parse_gates() -> None:
    tracks = [
        {"lan": "zh-CN", "type": 1, "subtitle_url": "ai.json"},
        {"lan": "zh-CN", "type": 0, "subtitle_url": "cc.json"},
    ]
    assert select_subtitle_track(tracks)["subtitle_url"] == "cc.json"
    assert ai_subtitle_origin_mismatch(GOOD_URL, aid=12345, cid=999) is False
    assert ai_subtitle_origin_mismatch(GOOD_URL, aid=123, cid=456) is True

    result = parse_subtitle_payload(SUB, language="zh-CN")
    assert result.status == "success" and result.text == "你好 世界"
    assert subtitle_integrity_error(result, 10) == ""
    assert "beyond" in subtitle_integrity_error(result, 2)
    assert "duration" in subtitle_integrity_error(result, None)
    empty = TranscriptionResult(status="success", text="x", segments=[])
    assert subtitle_integrity_error(empty, 10)
