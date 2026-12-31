"""采集落库：原始行 / 去重 / 过滤 / 价格快照（从 pipeline 拆出，保持模板方法可读）。

只被 `pipeline.execute_run` 的页循环调用；测试与采集器不直接依赖本模块。
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from . import repo
from .collectors.base import DedupeKind
from .filters import FilterDecision, UserRule, apply_builtin_filters, apply_user_rules
from .fingerprint import FINGERPRINT_ALGO, fingerprint_for
from .models import CollectBaseItem, CollectRawItem, GoodsPriceSnapshot

if TYPE_CHECKING:
    from app.modules.system.models import JobRun

    from .collectors.base import Collector
    from .models import CollectKeyword, CollectSubtask
    from .pipeline import ParsedItem


def _matches_keywords(item: ParsedItem, keywords: list[str]) -> bool:
    """标题/摘要任一命中关键词即算（与落库判定同口径，供详情补抓预筛复用）。"""
    haystack = f"{item.title} {item.summary or ''}"
    return any(keyword in haystack for keyword in keywords)


async def persist_items(
    *,
    session: AsyncSession,
    run: JobRun,
    subtask: CollectSubtask,
    keyword_row: CollectKeyword,
    collector: Collector,
    items: list[ParsedItem],
    now: datetime,
    match_keywords: list[str] | None = None,
    rules: list[UserRule] | None = None,
) -> tuple[int, int, int]:
    """落 raw + 关键词过滤 + 去重入基底；返回 (新增, 被过滤, 重复)。

    去重键按页批量取一次，item 循环内不查库：基底按指纹 IN 查询，价格按
    `source + sample_at IN` 查询；页内重复用内存集合判定。
    """
    info_type = collector.spec.info_type
    is_sample = collector.spec.dedupe_kind is DedupeKind.SAMPLE
    prepared: list[tuple[CollectRawItem, ParsedItem, str, FilterDecision]] = []

    for item in items:
        dedupe_key = item.extra.get("dedupe_key")
        fingerprint = fingerprint_for(
            source_url=item.source_url,
            title=item.title,
            source_name=item.source_name,
            published_at=item.published_at,
            dedupe_key=dedupe_key if isinstance(dedupe_key, str) else None,
        )
        if match_keywords and not _matches_keywords(item, match_keywords):
            decision = FilterDecision("keyword_miss", "未命中任一关键词")
        else:
            decision = apply_builtin_filters(
                title=item.title,
                summary=item.summary,
                published_at=item.published_at,
                now=now,
            )
            if not decision.filtered and rules:
                decision = apply_user_rules(
                    title=item.title, summary=item.summary, rules=rules
                )
        raw = CollectRawItem(
            run_id=run.id,
            keyword_id=keyword_row.id,
            subtask_id=subtask.id,
            source_url=item.source_url,
            payload={
                "title": item.title,
                "summary": item.summary,
                "author": item.author,
                "published_at": item.published_at.isoformat() if item.published_at else None,
                "source_name": item.source_name,
                **item.extra,
            },
            fingerprint=fingerprint,
            fingerprint_algo=FINGERPRINT_ALGO,
            fetched_at=now,
            filtered_by=decision.tag,
        )
        session.add(raw)
        prepared.append((raw, item, fingerprint, decision))

    price_parts: dict[int, tuple[str, str, str, datetime, Decimal]] = {}
    known_base: set[str] = set()
    known_price: set[tuple[str, str, str, str]] = set()
    if is_sample:
        for index, (_raw, item, _fingerprint, decision) in enumerate(prepared):
            if decision.filtered:
                continue
            parts = _price_values(collector.spec.price_category, item)
            if parts is not None:
                price_parts[index] = parts
        existing = await repo.existing_price_keys(
            session,
            source=collector.spec.code,
            sample_ats=[parts[3] for parts in price_parts.values()],
        )
        known_price = {_price_key(*row) for row in existing}
    else:
        fingerprints = [fp for _raw, _item, fp, decision in prepared if not decision.filtered]
        known_base = await repo.existing_fingerprints(
            session, subtask_id=subtask.id, fingerprints=fingerprints
        )
        if known_base:
            await repo.touch_base_items(
                session, subtask_id=subtask.id, fingerprints=list(known_base), now=now
            )

    new_count = 0
    filtered_count = 0
    duplicate_count = 0
    for index, (raw, item, fingerprint, decision) in enumerate(prepared):
        if decision.filtered:
            filtered_count += 1
            continue
        if is_sample:
            parts = price_parts.get(index)
            if parts is None:
                raw.filtered_by = "price_incomplete@1"
                filtered_count += 1
                continue
            category, region, variety, sample_at, price = parts
            key = _price_key(category, region, variety, sample_at)
            if key in known_price:
                duplicate_count += 1
                continue
            session.add(
                GoodsPriceSnapshot(
                    source=collector.spec.code,
                    category=category,
                    region=region,
                    variety=variety,
                    price=price,
                    unit=str(item.extra.get("unit") or "元/斤"),
                    sample_at=sample_at,
                    source_url=item.source_url,
                    raw={**item.extra, "fingerprint": fingerprint},
                )
            )
            known_price.add(key)
            new_count += 1
            continue
        if fingerprint in known_base:
            duplicate_count += 1
            continue
        session.add(
            CollectBaseItem(
                subtask_id=subtask.id,
                fingerprint=fingerprint,
                info_type=info_type,
                title=item.title,
                author=item.author,
                published_at=item.published_at,
                summary=item.summary,
                source_url=item.source_url,
                first_seen_at=now,
                last_seen_at=now,
            )
        )
        known_base.add(fingerprint)
        new_count += 1

    await session.flush()
    return new_count, filtered_count, duplicate_count


def _price_values(
    default_category: str, item: ParsedItem
) -> tuple[str, str, str, datetime, Decimal] | None:
    """取价格唯一键字段；缺字段返回 None（计入 price_incomplete 过滤）。"""
    region = str(item.extra.get("region") or "").strip()
    variety = str(item.extra.get("variety") or "").strip()
    category = str(item.extra.get("category") or default_category)
    sample_at = item.published_at
    try:
        price = Decimal(str(item.extra.get("price")))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not region or not variety or sample_at is None:
        return None
    return category, region, variety, sample_at, price


def _price_key(
    category: str, region: str, variety: str, sample_at: datetime
) -> tuple[str, str, str, str]:
    """价格去重键：时区统一为 UTC ISO，兼容 SQLite 回的无时区值。"""
    if sample_at.tzinfo is None:
        sample_at = sample_at.replace(tzinfo=UTC)
    return category, region, variety, sample_at.astimezone(UTC).isoformat()


