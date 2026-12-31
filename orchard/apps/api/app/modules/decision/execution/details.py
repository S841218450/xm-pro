"""两段式详情补抓（列表→详情）辅助：从 pipeline 拆出，守 600 行预警线。"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any

from ..collectors.base import FetchTarget
from ..pipeline_persist import _matches_keywords
from .http_fetcher import FetchBlocked

if TYPE_CHECKING:
    from ..pipeline import ExecuteContext, ParsedItem

DETAIL_LIMIT_PER_PAGE = 20


async def _enrich_details(
    items: list[ParsedItem],
    detail_parser_key: str,
    ctx: ExecuteContext,
    pacing: Any,
    keywords: list[str] | None = None,
) -> list[ParsedItem]:
    """两段式补抓：列表条目缺价格等字段时逐条抓详情并合并（可扇出多条）。

    只补抓命中 `keywords` 的条目，单页上限 `DETAIL_LIMIT_PER_PAGE`；单条失败保留
    列表数据，`FetchBlocked` 必须上抛以触发平台冷却。
    """
    enriched: list[ParsedItem] = []
    fetched = 0
    for item in items:
        if not item.source_url or fetched >= DETAIL_LIMIT_PER_PAGE:
            enriched.append(item)
            continue
        if keywords and not _matches_keywords(item, keywords):
            enriched.append(item)
            continue
        fetched += 1
        try:
            html = await ctx.fetcher.fetch(FetchTarget(url=item.source_url))
            detail_items = await ctx.parser.parse(
                parser_key=detail_parser_key, html=html, url=item.source_url
            )
        except Exception as exc:
            if _is_blocked(exc):
                raise
            enriched.append(item)
            continue
        if detail_items:
            enriched.extend(_merge_detail(item, detail) for detail in detail_items)
        else:
            enriched.append(item)
        await ctx.sleep(
            float(random.randint(pacing.key_pause_min_seconds, pacing.key_pause_max_seconds))
        )
    return enriched


def _merge_detail(item: ParsedItem, detail: ParsedItem | None) -> ParsedItem:
    """详情字段覆盖列表字段（详情的价格/摘要更准），缺的沿用列表值。"""
    from ..pipeline import ParsedItem as _ParsedItem

    if detail is None:
        return item
    return _ParsedItem(
        source_url=detail.source_url or item.source_url,
        title=detail.title or item.title,
        summary=detail.summary or item.summary,
        author=detail.author or item.author,
        published_at=detail.published_at or item.published_at,
        source_name=detail.source_name or item.source_name,
        extra={**item.extra, **detail.extra},
    )


def _is_blocked(exc: Exception) -> bool:
    """判断是否为「被目标站拒绝」（风控类，交 jobs 层冷却 / 人工 hold）。"""
    return isinstance(exc, FetchBlocked)
