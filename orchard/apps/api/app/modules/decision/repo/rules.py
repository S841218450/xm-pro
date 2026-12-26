"""过滤规则（用户配置）数据访问：CRUD 与启用规则列表。"""

from __future__ import annotations

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CollectFilterRule

ENABLED_RULES_LIMIT = 100


async def list_rules(
    session: AsyncSession,
    *,
    keyword: str | None,
    rule_code: str | None,
    enabled: bool | None,
    limit: int,
    offset: int,
) -> tuple[list[CollectFilterRule], int]:
    conditions: list[ColumnElement[bool]] = []
    if keyword:
        conditions.append(CollectFilterRule.name.icontains(keyword))
    if rule_code:
        conditions.append(CollectFilterRule.rule_code == rule_code)
    if enabled is not None:
        conditions.append(CollectFilterRule.enabled.is_(enabled))
    total = (
        await session.scalar(select(func.count(CollectFilterRule.id)).where(*conditions))
    ) or 0
    stmt = (
        select(CollectFilterRule)
        .where(*conditions)
        # guard: allow-DB-008 规则表行数 ≤100（跑批上限），全序扫描不建冗余索引
        .order_by(CollectFilterRule.updated_at.desc(), CollectFilterRule.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all()), total


async def get_rule(session: AsyncSession, rule_id: str) -> CollectFilterRule | None:
    return (
        await session.scalars(select(CollectFilterRule).where(CollectFilterRule.id == rule_id))
    ).first()


async def list_enabled_rules(session: AsyncSession) -> list[CollectFilterRule]:
    """启用中的用户规则（跑批按 version 顺序生效；数量有限）。"""
    stmt = (
        select(CollectFilterRule)
        .where(CollectFilterRule.enabled.is_(True))
        # guard: allow-DB-008 启用规则数 ≤100，按版本顺序全量读取不建冗余索引
        .order_by(CollectFilterRule.version, CollectFilterRule.id)
        .limit(ENABLED_RULES_LIMIT)
    )
    return list((await session.scalars(stmt)).all())
