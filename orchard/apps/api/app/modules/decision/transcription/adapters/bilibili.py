"""B 站转写 adapter：player/wbi/v2 字幕轨 → 选轨/归属/完整性门禁 → 字幕结果。

2026-12-30 voc 根因更正：必须走 `x/player/wbi/v2`（旧 player/v2 会随机返
别的视频 AI 轨）；aid+cid URL 校验、时长门禁、文本黑名单保留作异常兜底。
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, cast
from urllib.parse import urlencode, urljoin, urlsplit

from ...collectors.base import FetchTarget
from ...collectors.bilibili.collector import BASE_HEADERS
from ...collectors.bilibili.wbi import WbiKeyStore
from ...execution.http_fetcher import HttpxFetcher
from ...execution.request import prepare_target
from ..audio import (
    AudioPrepareError,
    PreparedAudio,
    audio_url_from_playurl_data,
    convert_to_wav,
    download_binary,
    wav_duration_seconds,
)
from ..contract import (
    MODE_DISABLED,
    SubtitleAttempt,
    TranscriptionJob,
    TranscriptionResult,
    build_transcription_fingerprint,
)

VIEW_URL = "https://api.bilibili.com/x/web-interface/view"
PLAYER_URL = "https://api.bilibili.com/x/player/wbi/v2"
PLAYURL_URL = "https://api.bilibili.com/x/player/playurl"
VIDEO_URL = "https://www.bilibili.com/video/{bvid}/"
DEFAULT_LANGUAGES = ("zh-CN", "zh", "en")
BV_RE = re.compile(r"BV[0-9A-Za-z]{10}")
AI_SUBTITLE_TOLERANCE = 2.0  # 秒（另加时长 2%）
AI_SUBTITLE_TOLERANCE_RATIO = 0.02
DURATION_TOLERANCE_MAX = 30.0
_TAG_RE = re.compile(r"<[^>]+>")


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


def _normalize_text(value: Any) -> str:
    text = _TAG_RE.sub(" ", html.unescape(str(value or "")))
    return " ".join(text.split())


def _is_ai_track(track: dict[str, Any]) -> bool:
    lan = str(track.get("lan") or track.get("lang") or "")
    return lan.lower().startswith("ai-") or str(track.get("type") or "").strip() == "1"


def _track_url(track: dict[str, Any]) -> str:
    return str(track.get("subtitle_url") or track.get("url") or "").strip()


def select_subtitle_track(
    tracks: list[dict[str, Any]], languages: tuple[str, ...] = DEFAULT_LANGUAGES
) -> dict[str, Any] | None:
    """按语言优先级选轨；同语言档 CC（type=0）优先于 AI 轨。"""
    usable = sorted(
        (track for track in tracks if isinstance(track, dict) and _track_url(track)),
        key=_is_ai_track,
    )
    normalized = [
        (str(track.get("lan") or track.get("lang") or "").lower(), track) for track in usable
    ]
    for language in languages:
        wanted = language.lower()
        for actual, track in normalized:
            if actual == wanted:
                return track
    for language in languages:
        wanted = language.lower().split("-", 1)[0]
        for actual, track in normalized:
            if actual == wanted or actual.split("-", 1)[0] == wanted:
                return track
    return None


def ai_subtitle_origin_mismatch(subtitle_url: str, *, aid: Any, cid: Any) -> bool:
    """AI 轨 CDN 文件名内嵌 aid+cid；数字前缀不匹配视为第三方轨（缺字段不误杀）。"""
    aid_text, cid_text = str(aid or "").strip(), str(cid or "").strip()
    if not aid_text or not cid_text:
        return False
    name = urlsplit(subtitle_url).path.rsplit("/", 1)[-1]
    match = re.match(r"^(\d+)", name)
    if not match:
        return True
    blob = match.group(1)
    return not (blob.startswith(aid_text) and blob[len(aid_text):].startswith(cid_text))


def parse_subtitle_payload(payload: Any, *, language: str = "") -> TranscriptionResult:
    """B 站字幕 JSON（body 列表，from/to/content）→ 转写结果。"""
    segments: list[dict[str, float | str]] = []
    if isinstance(payload, dict) and isinstance(payload.get("body"), list):
        for cue in payload["body"]:
            if not isinstance(cue, dict):
                continue
            start = _number(cue.get("from", cue.get("start")))
            end = _number(cue.get("to", cue.get("end")))
            text = _normalize_text(cue.get("content", cue.get("text", "")))
            if start is None or end is None or end <= start or not text:
                continue
            segments.append({"start": start, "end": end, "text": text})
    return TranscriptionResult(
        text=" ".join(str(segment["text"]) for segment in segments),
        segments=segments,
        source="subtitle",
        language=language,
        status="success" if segments else "failed",
    )


def subtitle_integrity_error(
    result: TranscriptionResult, video_duration: float | None
) -> str:
    """字幕 success 前的时间轴门禁：无时长 / 空段 / 越界一律拒收。"""
    if result.status != "success":
        return "subtitle has no usable text or segments"
    if not result.text.strip() or not result.segments:
        return "subtitle has no usable text or segments"
    if video_duration is None or video_duration <= 0:
        return "video duration unavailable for subtitle validation"
    tolerance = min(
        DURATION_TOLERANCE_MAX,
        max(AI_SUBTITLE_TOLERANCE, video_duration * AI_SUBTITLE_TOLERANCE_RATIO),
    )
    max_end = 0.0
    for segment in result.segments:
        start = _number(segment.get("start"))
        end = _number(segment.get("end"))
        if start is None or end is None or end <= start or start < -tolerance:
            return "subtitle has invalid segment time range"
        max_end = max(max_end, end)
    if max_end > video_duration + tolerance:
        return f"subtitle ends at {max_end:g}s beyond video duration {video_duration:g}s"
    return ""


def normalized_transcript_text_sha256(text: str) -> str:
    """折叠空白后的文本 sha256（黑名单指纹）。"""
    return hashlib.sha256(" ".join(str(text or "").split()).encode("utf-8")).hexdigest()


def _unwrap_data(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return cast(dict[str, Any], payload["data"])
    return payload if isinstance(payload, dict) else {}


def subtitle_tracks(player_data: dict[str, Any]) -> list[dict[str, Any]]:
    subtitle = player_data.get("subtitle")
    if isinstance(subtitle, dict):
        tracks = subtitle.get("subtitles") or subtitle.get("list")
    else:
        tracks = subtitle
    return [track for track in tracks or [] if isinstance(track, dict)]


def track_url_absolute(track: dict[str, Any]) -> str:
    return urljoin("https://api.bilibili.com", _track_url(track))


@dataclass
class BilibiliTranscriptionAdapter:
    """B 站适配器：用现有 HttpxFetcher + WBI 签名取字幕。"""

    platforms: ClassVar[tuple[str, ...]] = ("bilibili",)
    platform_aliases: ClassVar[tuple[str, ...]] = ("bili", "b站", "哔哩哔哩")
    fetcher: Any = field(default_factory=HttpxFetcher)
    key_store: WbiKeyStore = field(default_factory=WbiKeyStore)
    languages: tuple[str, ...] = DEFAULT_LANGUAGES
    validation_enabled: bool = True

    def build_fingerprint(self, job: TranscriptionJob) -> str:
        mode = str(job.request.get("mode") or MODE_DISABLED)
        return build_transcription_fingerprint(
            job.request, mode=mode, version="bilibili-async-v1"
        )

    def video_id_from_source(self, source_url: str) -> str:
        match = BV_RE.search(source_url or "")
        return match.group(0) if match else ""

    def validate_job(self, job: TranscriptionJob) -> TranscriptionResult | None:
        if not job.video_id:
            return TranscriptionResult(status="failed", error="missing video_id")
        if not job.video_id.startswith("BV"):
            return TranscriptionResult(status="failed", error="only BV video_id is supported")
        return None

    async def _get_text(self, url: str, *, referer: str, sign: bool = False) -> str:
        target = FetchTarget(url=url, headers={**BASE_HEADERS, "Referer": referer})
        if sign:
            target = FetchTarget(
                url=url,
                headers={**BASE_HEADERS, "Referer": referer},
                sign=self.key_store.sign,
            )
            target = await prepare_target(target, self.fetcher)
        text: Any = await self.fetcher.fetch(target)
        return str(text)

    async def fetch_subtitles(self, job: TranscriptionJob) -> SubtitleAttempt:
        bvid = job.video_id
        referer = VIDEO_URL.format(bvid=bvid)
        try:
            view_json = json.loads(
                await self._get_text(f"{VIEW_URL}?{urlencode({'bvid': bvid})}", referer=referer)
            )
            if view_json.get("code") != 0:
                return SubtitleAttempt(error=f"view failed: {view_json.get('message')}")
            view_data = _unwrap_data(view_json)
            aid = view_data.get("aid")
            cid = view_data.get("cid")
            pages = view_data.get("pages")
            if not cid and isinstance(pages, list) and pages and isinstance(pages[0], dict):
                cid = pages[0].get("cid")
            duration = _number(view_data.get("duration"))
            if not cid:
                return SubtitleAttempt(error="video has no cid")
            player_url = f"{PLAYER_URL}?{urlencode({'bvid': bvid, 'cid': str(cid)})}"
            player_json = json.loads(await self._get_text(player_url, referer=referer, sign=True))
            if player_json.get("code") != 0:
                return SubtitleAttempt(error=f"player failed: {player_json.get('message')}")
            tracks = list(subtitle_tracks(_unwrap_data(player_json)))
            if not tracks:
                return SubtitleAttempt(error="no subtitle tracks")
            errors: list[str] = []
            while tracks:
                track = select_subtitle_track(tracks, self.languages) or tracks[0]
                tracks.remove(track)
                subtitle_url = track_url_absolute(track)
                if not subtitle_url:
                    errors.append("skipped:url_empty")
                    continue
                if _is_ai_track(track) and self.validation_enabled:
                    if ai_subtitle_origin_mismatch(subtitle_url, aid=aid, cid=cid):
                        errors.append("rejected:origin_mismatch")
                        continue
                try:
                    payload = json.loads(await self._get_text(subtitle_url, referer=referer))
                except Exception as exc:  # noqa: BLE001 - 逐轨失败继续试下一轨
                    errors.append(f"fetch {type(exc).__name__}")
                    continue
                result = parse_subtitle_payload(
                    payload, language=str(track.get("lan") or track.get("lang") or "")
                )
                rejection = subtitle_integrity_error(result, duration)
                if rejection:
                    errors.append(rejection)
                    continue
                return SubtitleAttempt(result=result)
            return SubtitleAttempt(error="; ".join(errors[:5]) or "no usable subtitle track")
        except Exception as exc:  # noqa: BLE001 - 字幕可为不可用，交降级 ASR
            return SubtitleAttempt(error=f"{type(exc).__name__}: {str(exc)[:160]}")

    async def prepare_audio(
        self, job: TranscriptionJob, work_dir: Path
    ) -> PreparedAudio | None:
        """playurl(fnval=16) → DASH 音轨 → 下载 m4s → 16k/mono WAV。"""
        bvid = job.video_id
        referer = VIDEO_URL.format(bvid=bvid)
        view_json = json.loads(
            await self._get_text(f"{VIEW_URL}?{urlencode({'bvid': bvid})}", referer=referer)
        )
        if view_json.get("code") != 0:
            raise AudioPrepareError(f"view failed: {view_json.get('message')}")
        view = _unwrap_data(view_json)
        cid = view.get("cid")
        pages = view.get("pages")
        if not cid and isinstance(pages, list) and pages and isinstance(pages[0], dict):
            cid = pages[0].get("cid")
        if not cid:
            raise AudioPrepareError("video has no cid")
        duration = _number(view.get("duration"))
        requested_max = _number(job.request.get("max_duration_seconds"))
        if requested_max is not None and duration is not None and duration > requested_max:
            raise AudioPrepareError(f"video duration {duration:g}s exceeds max {requested_max:g}s")

        play_json = json.loads(
            await self._get_text(
                f"{PLAYURL_URL}?{urlencode({'bvid': bvid, 'cid': str(cid), 'fnval': 16})}",
                referer=referer,
            )
        )
        if play_json.get("code") != 0:
            raise AudioPrepareError(f"playurl failed: {play_json.get('message')}")
        audio_url = audio_url_from_playurl_data(_unwrap_data(play_json))
        if not audio_url:
            raise AudioPrepareError("playurl has no audio track")
        work_dir.mkdir(parents=True, exist_ok=True)
        stem = uuid.uuid4().hex
        source = work_dir / f"bilibili-{stem}.m4s"
        wav = work_dir / f"bilibili-{stem}.wav"
        await download_binary(
            urljoin("https://api.bilibili.com", audio_url),
            source,
            {**BASE_HEADERS, "Referer": referer},
        )
        await convert_to_wav(source, wav)
        measured = wav_duration_seconds(wav)
        if requested_max is not None and measured > requested_max + 2:
            raise AudioPrepareError(
                f"converted wav {measured:g}s exceeds max {requested_max:g}s"
            )
        return PreparedAudio(path=wav, cleanup=(source, wav))

    async def build_record(
        self, job: TranscriptionJob, result: TranscriptionResult
    ) -> dict[str, Any] | None:
        if result.status != "success" or not result.text.strip():
            return None
        return {
            "transcript_text": result.text,
            "transcript_source": result.source or None,
            "transcript_model": result.model or None,
        }
