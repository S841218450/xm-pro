"""采集工作台：清洗漏斗（近 N 日聚合）+ 告警列表（冷却 / 熔断 / 空结果 / 失败轮次）。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.utils import utc_now

from .. import repo
from ..collectors import list_collectors
from ..cooldown import CooldownStore
from ..schemas import AlertOut, FunnelLayerOut, FunnelOut, WorkbenchAlertsOut

ALERT_WINDOW_HOURS = 24
MAX_ALERTS = 20
EVENT_TITLES = {
    "blocked": "平台被拒（已转入冷却）",
    "circuit_open": "空结果熔断",
    "empty_result": "本轮 0 条",
}
EVENT_LEVELS = {"blocked": "alert", "circuit_open": "alert", "empty_result": "warn"}


def _int(stats: dict[str, Any] | None, key: str) -> int:
    value = (stats or {}).get(key)
    return value if isinstance(value, int) else 0


def _human_seconds(seconds: int) -> str:
    if seconds >= 3600:
        return f"{seconds // 3600} 小时 {(seconds % 3600) // 60} 分"
    if seconds >= 60:
        return f"{seconds // 60} 分钟"
    return f"{seconds} 秒"


async def funnel_summary(session: AsyncSession, days: int) -> FunnelOut:
    """总体漏斗：窗口内全部采集 run 统计求和。

    L1 初始数据（raw 行）→ 流失 = 规则/关键词过滤 + 去重 → L2 过滤去重后 → L3 最终入库。
    """
    since = utc_now() - timedelta(days=days)
    rows = await repo.window_job_stats(session, since=since)
    fetched = filtered = duplicate = persisted = 0
    for stats, _status, _scope in rows:
        fetched += _int(stats, "fetched")
        filtered += _int(stats, "filtered")
        duplicate += _int(stats, "duplicate")
        persisted += _int(stats, "persisted")
    passed = max(fetched - filtered - duplicate, 0)
    layers = [
        FunnelLayerOut(key="raw", label="初始数据（抓取行）", count=fetched),
        FunnelLayerOut(
            key="passed",
            label="过滤去重后",
            count=passed,
            drop_filtered=filtered,
            drop_duplicated=duplicate,
        ),
        FunnelLayerOut(key="persisted", label="最终入库", count=persisted),
    ]
    return FunnelOut(window_days=days, runs=len(rows), layers=layers)


def _sort_key(item: AlertOut) -> tuple[int, float]:
    occurred = item.occurred_at.timestamp() if item.occurred_at else 0.0
    return (0 if item.level == "alert" else 1, -occurred)


async def workbench_alerts(
    session: AsyncSession, cooldown: CooldownStore
) -> WorkbenchAlertsOut:
    """告警列表：当前冷却（实时 TTL）+ 近 24h 异常事件 + 近 24h 失败轮次聚合。"""
    specs = list_collectors(enabled_only=False)
    names = {spec.code: spec.name for spec in specs}
    ttls = await asyncio.gather(
        *(cooldown.ttl(spec.code) for spec in specs), return_exceptions=True
    )
    items: list[AlertOut] = []
    for spec, ttl in zip(specs, ttls, strict=True):
        if isinstance(ttl, BaseException) or ttl <= 0:
            continue
        items.append(
            AlertOut(
                level="alert",
                kind="cooldown",
                collector_code=spec.code,
                title=f"{spec.name}冷却中",
                message=(
                    f"平台冷却剩余 {_human_seconds(int(ttl))}，"
                    "冷却期内调度与手动触发都会跳过"
                ),
            )
        )

    since = utc_now() - timedelta(hours=ALERT_WINDOW_HOURS)
    for run_id, stage, message, scope_key, created in await repo.alert_events_since(
        session, since=since
    ):
        items.append(
            AlertOut(
                level=EVENT_LEVELS.get(stage, "warn"),
                kind=stage,
                collector_code=scope_key,
                title=EVENT_TITLES.get(stage, stage),
                message=message,
                run_id=run_id,
                occurred_at=created,
            )
        )

    failures: dict[str, list[tuple[str, str | None, datetime | None]]] = {}
    for run_id, scope, error, finished in await repo.failed_runs_since(session, since=since):
        if (error or "").startswith("blocked:"):
            continue  # 被拒的轮次已由 blocked 事件覆盖
        failures.setdefault(scope or "unknown", []).append((run_id, error, finished))
    for scope, rows in failures.items():
        last_run, last_error, last_at = rows[0]
        label = names.get(scope, scope)
        items.append(
            AlertOut(
                level="warn",
                kind="failed",
                collector_code=None if scope == "unknown" else scope,
                title=f"{label} 近 {ALERT_WINDOW_HOURS} 小时失败 {len(rows)} 轮",
                message=(last_error or "未知错误")[:200],
                run_id=last_run,
                occurred_at=last_at,
            )
        )

    items.sort(key=_sort_key)
    return WorkbenchAlertsOut(items=items[:MAX_ALERTS])
