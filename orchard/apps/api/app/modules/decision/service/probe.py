"""意图换参数草稿与试采（单页、限 10 条、不落库；决策 2026-12-22 §3.3/§3.5）。

前置检查（采集总开关、采集器停用、平台冷却）一律不绕行：被拒返回 20xx 业务码，
冷却被拒时在消息里带剩余 TTL。
"""

from __future__ import annotations

import time
from typing import Any

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    COLLECT_PARAM_INVALID,
    DECISION_COLLECT_DISABLED,
    DECISION_COOLDOWN_ACTIVE,
    DECISION_PROBE_BLOCKED,
    DECISION_PROBE_FAILED,
)
from app.core.http.exceptions import BizError

from ..collectors import (
    ParamDraft,
    get_collector,
    get_collector_impl,
    get_param_builder,
)
from ..collectors.builders import default_keywords
from ..cooldown import CooldownStore
from ..execution.http_fetcher import FetchBlocked, FetchError, HttpxFetcher
from ..execution.js_parser import NodeParser, ParserError, ParserUnavailable
from ..execution.request import prepare_target
from ..ops.settings import get_setting
from ..pipeline import Fetcher, ParsedItem, Parser
from ..schemas import ParamDraftIn, ParamDraftOut, ProbeIn, ProbeItemOut, ProbeOut

PROBE_LIMIT = 10


def _require_enabled_collector(code: str) -> Any:
    spec = get_collector(code)
    if spec is None or not spec.enabled:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器不存在或已停用：{code}")
    return spec


def _validate_params(spec: Any, params: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed: dict[str, Any] = spec.params_schema.model_validate(params).model_dump()
        return parsed
    except ValidationError as exc:
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first["loc"]) or "(根)"
        raise BizError(
            COLLECT_PARAM_INVALID, f"采集参数不合法：{location} {first['msg']}"
        ) from exc


def build_param_draft(code: str, payload: ParamDraftIn) -> ParamDraftOut:
    """把结构化意图换成参数草稿：无构建器的采集器只回通用关键词。"""
    spec = _require_enabled_collector(code)
    builder = get_param_builder(code)
    if builder is None:
        draft = ParamDraft(keywords=default_keywords(payload.target_intent))
    else:
        draft = builder(payload.target_intent)
    return ParamDraftOut(
        collector_code=spec.code,
        params=draft.params,
        keywords=draft.keywords,
        note=draft.note,
        manual_hint=draft.manual_hint,
        has_builder=builder is not None,
    )


def _matches(item: ParsedItem, keywords: list[str]) -> bool:
    if not keywords:
        return True
    haystack = f"{item.title} {item.summary or ''}"
    return any(keyword in haystack for keyword in keywords)


async def _require_probe_allowed(
    session: AsyncSession, code: str, cooldown: CooldownStore
) -> None:
    setting = await get_setting(session)
    if not setting.enabled or code in setting.disabled_collectors:
        raise BizError(
            DECISION_COLLECT_DISABLED, "采集已关闭：先打开总开关与该采集器开关"
        )
    if await cooldown.active(code):
        remaining = await cooldown.ttl(code)
        raise BizError(
            DECISION_COOLDOWN_ACTIVE, f"平台冷却中，剩余 {remaining} 秒后再试"
        )


async def probe_collector(
    session: AsyncSession,
    code: str,
    payload: ProbeIn,
    *,
    cooldown: CooldownStore,
    fetcher: Fetcher | None = None,
    parser: Parser | None = None,
) -> ProbeOut:
    """试采一页：真实抓取 + 解析，返回前 10 条并标注是否命中关键词；不写任何表。"""
    spec = _require_enabled_collector(code)
    await _require_probe_allowed(session, code, cooldown)
    impl = get_collector_impl(code)
    if impl is None:
        raise BizError(COLLECT_COLLECTOR_NOT_FOUND, f"采集器未实现：{code}")

    params = _validate_params(spec, payload.params or spec.default_params)
    keywords = [word.strip() for word in payload.keywords if word.strip()]
    targets = await impl.build_targets(
        keyword=keywords[0] if keywords else "*", page_cursor="1", params=params
    )
    if not targets:
        return ProbeOut(collector_code=code, note="该配置没有可抓取的地址，请检查参数")

    active_fetcher = fetcher or HttpxFetcher()
    active_parser = parser or NodeParser()
    target = targets[0]
    try:
        target = await prepare_target(target, active_fetcher)
    except FetchBlocked as exc:
        raise BizError(
            DECISION_PROBE_BLOCKED,
            f"目标站拒绝试采（{exc.status}），请稍后再试或先检查风控设置",
        ) from exc
    except FetchError as exc:
        raise BizError(DECISION_PROBE_FAILED, f"试采抓取失败：{exc}") from exc
    started = time.monotonic()
    html = await _fetch(active_fetcher, target)
    items = await _parse(active_parser, spec.parser_key, html, target.url)
    elapsed_ms = int((time.monotonic() - started) * 1000)

    returned = items[:PROBE_LIMIT]
    return ProbeOut(
        collector_code=code,
        target_url=target.url,
        parsed=len(items),
        returned=len(returned),
        truncated=len(items) > PROBE_LIMIT,
        elapsed_ms=elapsed_ms,
        items=[
            ProbeItemOut(
                title=item.title,
                source_url=item.source_url,
                summary=item.summary,
                published_at=item.published_at,
                matched=_matches(item, keywords),
                extra=dict(item.extra),
            )
            for item in returned
        ],
        note="试采仅取第 1 页前 10 条，不落库、不补详情；被过滤/关键词未命中的条目在上方标出",
    )


async def _fetch(fetcher: Fetcher, target: Any) -> str:
    try:
        return await fetcher.fetch(target)
    except FetchBlocked as exc:
        raise BizError(
            DECISION_PROBE_BLOCKED,
            f"目标站拒绝试采（{exc.status}），请稍后再试或先检查风控设置",
        ) from exc
    except FetchError as exc:
        raise BizError(DECISION_PROBE_FAILED, f"试采抓取失败：{exc}") from exc


async def _parse(parser: Parser, parser_key: str, html: str, url: str) -> list[ParsedItem]:
    try:
        return await parser.parse(parser_key=parser_key, html=html, url=url)
    except (ParserUnavailable, ParserError) as exc:
        raise BizError(DECISION_PROBE_FAILED, f"试采解析失败：{exc}") from exc
