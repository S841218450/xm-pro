"""PG 表即队列：入队、领取（含平台内串行）、续租、回收、退避。

口径见 [采集链路与 PG 队列](../../../../docs/决策/2026-12-10-采集链路与PG队列.md)。

设计要点：
- 领取用单条 `UPDATE ... RETURNING`，SQLite 3.35+ 与 PG 都支持，测试不必起 PG；
- `scope_key` 串行：同一 scope_key 同时只允许一个 running（平台内并发固定 1）；
- 租约 `lease_expires_at`：执行中续租，reaper 只回收过期租约，长任务不会被误杀；
- 退避：`attempts` 指数增长，达 `retry_cap` 落 `failed` 终态。
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from loguru import logger
from sqlalchemy import CursorResult, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.utils import utc_now

from .models import (
    JOB_FAILED,
    JOB_PENDING,
    JOB_RUNNING,
    JOB_SUCCEEDED,
    JobEvent,
    JobRun,
)

DEFAULT_LEASE_SECONDS = 180
DEFAULT_RETRY_CAP = 3
BACKOFF_BASE_SECONDS = 60
BACKOFF_MAX_SECONDS = 3600


async def enqueue(
    session: AsyncSession,
    *,
    type_: str,
    payload: dict[str, Any] | None = None,
    scope_key: str | None = None,
    dedupe_key: str | None = None,
    priority: int = 0,
    run_after: datetime | None = None,
) -> JobRun:
    """入队一行；`dedupe_key` 命中唯一索引时由调用方捕获 IntegrityError。"""
    run = JobRun(
        type=type_,
        payload=payload or {},
        scope_key=scope_key,
        dedupe_key=dedupe_key,
        priority=priority,
        attempts=0,
        status=JOB_PENDING,
        run_after=run_after or utc_now(),
    )
    session.add(run)
    await session.flush()
    return run


async def claim(
    session: AsyncSession,
    *,
    worker_id: str,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    max_concurrent: int = 4,
    type_: str | None = None,
    now: datetime | None = None,
) -> JobRun | None:
    """领取一个待执行任务；无可用任务返回 None。

    条件：pending 且到点、全局 running 数未超上限、且其 scope_key 无 running。
    """
    current = now or utc_now()
    candidate = aliased(JobRun)
    running = aliased(JobRun)

    stmt = (
        select(candidate.id)
        .where(candidate.status == JOB_PENDING, candidate.run_after <= current)
        .where(
            (candidate.scope_key.is_(None))
            | ~(
                select(1)
                .select_from(running)
                .where(running.status == JOB_RUNNING, running.scope_key == candidate.scope_key)
                .exists()
            )
        )
        .where(
            select(func.count())
            .select_from(running)
            .where(running.status == JOB_RUNNING)
            .scalar_subquery()
            < max_concurrent
        )
        .order_by(candidate.priority.desc(), candidate.id)
        .limit(1)
    )
    if type_ is not None:
        stmt = stmt.where(candidate.type == type_)

    claim_stmt = (
        update(JobRun)
        .where(JobRun.id == stmt.scalar_subquery())
        .values(
            status=JOB_RUNNING,
            worker_id=worker_id,
            lease_expires_at=current + timedelta(seconds=lease_seconds),
            started_at=func.coalesce(JobRun.started_at, current),
            attempts=JobRun.attempts + 1,
        )
        .returning(JobRun.id, JobRun.type, JobRun.payload, JobRun.attempts, JobRun.scope_key)
    )
    row = (await session.execute(claim_stmt)).first()
    if row is None:
        return None
    return JobRun(
        id=row.id,
        type=row.type,
        payload=row.payload,
        attempts=row.attempts,
        scope_key=row.scope_key,
        status=JOB_RUNNING,
    )


async def renew(
    session: AsyncSession,
    run_id: str,
    worker_id: str,
    *,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    now: datetime | None = None,
) -> bool:
    """续租：只有持有者能续；返回是否续上。"""
    current = now or utc_now()
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(JobRun)
            .where(
                JobRun.id == run_id,
                JobRun.worker_id == worker_id,
                JobRun.status == JOB_RUNNING,
            )
            .values(lease_expires_at=current + timedelta(seconds=lease_seconds))
        ),
    )
    return bool(result.rowcount > 0)


async def finish(
    session: AsyncSession,
    run_id: str,
    *,
    status: str = JOB_SUCCEEDED,
    stats: dict[str, Any] | None = None,
    error: str | None = None,
    now: datetime | None = None,
) -> None:
    """写终态（succeeded / canceled）。"""
    current = now or utc_now()
    await session.execute(
        update(JobRun)
        .where(JobRun.id == run_id)
        .values(
            status=status,
            stats=stats if stats is not None else JobRun.stats,
            error=error,
            finished_at=current,
            lease_expires_at=None,
        )
    )


def backoff_delay(attempts: int, *, base: int = BACKOFF_BASE_SECONDS) -> int:
    """指数退避 + 抖动：base * 2^(attempts-1)，上限 1 小时。"""
    raw = base * (2 ** max(attempts - 1, 0))
    capped = min(raw, BACKOFF_MAX_SECONDS)
    return int(capped * (0.8 + random.random() * 0.4))


async def fail(
    session: AsyncSession,
    run_id: str,
    error: str,
    *,
    retry_cap: int = DEFAULT_RETRY_CAP,
    now: datetime | None = None,
) -> str:
    """失败处理：未到重试上限回 pending（带退避），否则落 failed。返回新状态。"""
    current = now or utc_now()
    attempts = (
        await session.scalar(select(JobRun.attempts).where(JobRun.id == run_id))
    ) or 0
    if attempts >= retry_cap:
        await finish(session, run_id, status=JOB_FAILED, error=error, now=current)
        return JOB_FAILED

    delay = backoff_delay(attempts)
    await session.execute(
        update(JobRun)
        .where(JobRun.id == run_id)
        .values(
            status=JOB_PENDING,
            error=error,
            worker_id=None,
            lease_expires_at=None,
            run_after=current + timedelta(seconds=delay),
        )
    )
    return JOB_PENDING


async def reap(session: AsyncSession, *, now: datetime | None = None) -> int:
    """回收僵尸任务：租约过期的 running 回 pending（attempts 保留）。"""
    current = now or utc_now()
    expired = list(
        (
            await session.scalars(
                select(JobRun.id).where(
                    JobRun.status == JOB_RUNNING,
                    JobRun.lease_expires_at.is_not(None),
                    JobRun.lease_expires_at < current,
                )
            )
        ).all()
    )
    if not expired:
        return 0
    result = cast(
        CursorResult[Any],
        await session.execute(
            update(JobRun)
            .where(JobRun.id.in_(expired))
            .values(status=JOB_PENDING, worker_id=None, lease_expires_at=None, run_after=current)
        ),
    )
    for run_id in expired:
        # 回收在时间线留痕：否则「任务为什么被重跑」在事件流里无迹可寻
        await add_event(
            session, run_id, "reap", "租约过期，任务被回收回队列重新排队", level="warning"
        )
    return int(result.rowcount or 0)


async def add_event(
    session: AsyncSession,
    run_id: str,
    stage: str,
    message: str,
    *,
    level: str = "info",
    payload: dict[str, Any] | None = None,
) -> None:
    """追加一条执行事件（seq 为当前最大 + 1），并以同一 run_id/stage 写 loguru。"""
    last_seq = (
        await session.scalar(select(func.max(JobEvent.seq)).where(JobEvent.run_id == run_id))
    ) or 0
    session.add(
        JobEvent(
            run_id=run_id,
            seq=last_seq + 1,
            stage=stage,
            level=level,
            message=message,
            payload=payload,
        )
    )
    await session.flush()
    # 日志与事件同源同序：trace_id=run_id，stage 固定，file sink 开启时落盘
    logger.bind(run_id=run_id, stage=stage).log(level.upper(), message)


def utc_now_or(value: datetime | None) -> datetime:
    """测试辅助：统一时区。"""
    return value or datetime.now(UTC)
