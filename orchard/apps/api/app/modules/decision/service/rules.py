"""过滤规则业务：CRUD、停用、试匹配（粘贴标题即时判定，不落库不回源）。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http.error_codes import COLLECT_PARAM_INVALID, DECISION_RULE_NOT_FOUND
from app.core.http.exceptions import BizError
from app.core.utils import utc_now

from .. import repo
from ..filters import apply_builtin_filters, apply_user_rules
from ..models import CollectFilterRule
from ..schemas import (
    FilterRuleIn,
    FilterRuleOut,
    FilterRuleQuery,
    FilterRuleUpdate,
    RuleTestHitOut,
    RuleTestIn,
    RuleTestOut,
)


def _words_of(row: CollectFilterRule) -> list[str]:
    raw = (row.params or {}).get("words", [])
    if not isinstance(raw, list):
        return []
    return [str(word) for word in raw]


def _clean_words(words: list[str]) -> list[str]:
    cleaned: list[str] = []
    for word in words:
        text = word.strip()
        if text and text not in cleaned:
            cleaned.append(text)
    if not cleaned:
        raise BizError(COLLECT_PARAM_INVALID, "规则关键词不能为空")
    return cleaned


def rule_out(row: CollectFilterRule) -> FilterRuleOut:
    return FilterRuleOut(
        id=row.id,
        name=row.name,
        rule_code=row.rule_code,
        words=_words_of(row),
        enabled=row.enabled,
        version=row.version,
        updated_at=row.updated_at,
    )


async def list_rules(session: AsyncSession, q: FilterRuleQuery) -> tuple[list[FilterRuleOut], int]:
    rows, total = await repo.list_rules(
        session,
        keyword=q.keyword,
        rule_code=q.rule_code,
        enabled=q.enabled,
        limit=q.page_size,
        offset=q.offset,
    )
    return [rule_out(row) for row in rows], total


async def create_rule(session: AsyncSession, payload: FilterRuleIn) -> FilterRuleOut:
    row = CollectFilterRule(
        name=payload.name.strip(),
        rule_code=payload.rule_code,
        params={"words": _clean_words(payload.words)},
        enabled=payload.enabled,
        version=1,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return rule_out(row)


async def _require_rule(session: AsyncSession, rule_id: str) -> CollectFilterRule:
    row = await repo.get_rule(session, rule_id)
    if row is None:
        raise BizError(DECISION_RULE_NOT_FOUND, "过滤规则不存在")
    return row


async def update_rule(
    session: AsyncSession, rule_id: str, payload: FilterRuleUpdate
) -> FilterRuleOut:
    """修改即升版本：跑批按当时版本落 `filtered_by = rule_code@version`。"""
    row = await _require_rule(session, rule_id)
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.words is not None:
        row.params = {"words": _clean_words(payload.words)}
    if payload.enabled is not None:
        row.enabled = payload.enabled
    row.version += 1
    await session.flush()
    await session.refresh(row)
    return rule_out(row)


async def disable_rule(session: AsyncSession, rule_id: str) -> None:
    """停用而非物理删除：历史 `filtered_by` 标签仍指向该规则版本。"""
    row = await _require_rule(session, rule_id)
    row.enabled = False
    await session.flush()


def rule_tuples(rows: list[CollectFilterRule]) -> list[tuple[str, tuple[str, ...], int]]:
    return [(row.rule_code, tuple(_words_of(row)), row.version) for row in rows]


async def test_rules(session: AsyncSession, payload: RuleTestIn) -> RuleTestOut:
    """试匹配：内置规则先跑，未挡则按启用的用户规则顺序试（不写任何表）。"""
    builtin = apply_builtin_filters(
        title=payload.title,
        summary=payload.summary,
        published_at=None,
        now=utc_now(),
    )
    hits: list[RuleTestHitOut] = []
    if builtin.tag is not None:
        hits.append(RuleTestHitOut(tag=builtin.tag, message=builtin.reason or "内置规则命中"))
    rules = rule_tuples(await repo.list_enabled_rules(session))
    for rule_code, words, version in rules:
        decision = apply_user_rules(
            title=payload.title,
            summary=payload.summary,
            rules=[(rule_code, words, version)],
        )
        if decision.tag is not None:
            hits.append(
                RuleTestHitOut(tag=decision.tag, message=decision.reason or rule_code)
            )
    first = hits[0] if hits else None
    return RuleTestOut(
        filtered=first is not None,
        tag=first.tag if first else None,
        message=first.message if first else None,
        hits=hits,
    )
