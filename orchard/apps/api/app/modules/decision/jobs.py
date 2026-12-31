"""采集任务处理器：把 pipeline 接到队列上（含冷却与失败退避）。

职责边界：consumer 只负责领取/续租/回收；本文件负责「一次采集 run 怎么跑、
被风控拒绝怎么办、抛错怎么退避」。业务编排仍在 pipeline。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.system import queue
from app.modules.system.models import JobRun

from . import pipeline
from .cooldown import (
    EMPTY_STREAK_THRESHOLD,
    MAX_COOLDOWN_SECONDS,
    CooldownStore,
    cooldown_seconds_for,
    plan_cooldown_seconds,
)
from .execution.failures import FailureKind
from .execution.http_fetcher import FetchBlocked
from .execution.snapshots import save_failure_snapshot
from .models import CollectSubtask
from .ops import settings
from .ops.settings import is_enabled
from .pipeline import ExecuteContext, Fetcher, Parser

# 与 queue.DEFAULT_RETRY_CAP 一致；计划级 retry_cap 接入后从 plan 读取
DEFAULT_RETRY_CAP = 3


@dataclass(frozen=True)
class CollectDeps:
    """执行依赖：生产用 httpx + Node 桥 + 真实 sleep，测试注入内存桩。"""

    fetcher: Fetcher
    parser: Parser
    sleep: Callable[[float], Awaitable[None]]
    cooldown: CooldownStore


def make_collect_handler(
    session_factory: async_sessionmaker[AsyncSession], deps: CollectDeps
) -> Callable[[JobRun], Awaitable[None]]:
    async def handle(run: JobRun) -> None:
        from .collectors import get_collector_impl

        async with session_factory() as session:
            # 一键关停可能发生在入队之后：worker 领取时再判一次，取消而不是继续爬
            if not await is_enabled(session, run.scope_key):
                await queue.add_event(
                    session, run.id, "finish", "采集已关闭，取消本轮", level="warning"
                )
                await queue.finish(session, run.id, status="canceled", error="采集已关闭")
                await session.commit()
                return
            # 登录失效待人工处理期间不再自动重试（队列里残留的旧 run 也取消）
            if await settings.is_login_held(session, run.scope_key or ""):
                await queue.add_event(
                    session,
                    run.id,
                    "finish",
                    "登录态待人工处理，取消本轮（解除后由调度重新入队）",
                    level="warning",
                    payload={"failure_kind": FailureKind.BLOCKED_LOGIN.value},
                )
                await queue.finish(
                    session, run.id, status="canceled", error="登录态待人工处理"
                )
                await session.commit()
                return

            subtask_id = str(run.payload.get("subtask_id", ""))
            subtask = await session.get(CollectSubtask, subtask_id)
            if subtask is None:
                await queue.finish(
                    session, run.id, status="failed", error=f"子任务不存在：{subtask_id}"
                )
                await session.commit()
                return

            collector = get_collector_impl(subtask.collector_code)
            if collector is None:
                await queue.finish(
                    session,
                    run.id,
                    status="failed",
                    error=f"采集器未实现：{subtask.collector_code}",
                )
                await session.commit()
                return

            ctx = ExecuteContext(fetcher=deps.fetcher, parser=deps.parser, sleep=deps.sleep)
            try:
                stats = await pipeline.execute_run(session, run, collector, ctx)
            except FetchBlocked as exc:
                await _handle_blocked(session, run, subtask, deps, exc)
            except Exception as exc:
                kind = getattr(exc, "failure_kind", None)
                payload: dict[str, object] = {"error": str(exc)[:200]}
                if isinstance(kind, FailureKind):
                    payload["failure_kind"] = kind.value
                    await _record_failure_kind(session, run.id, kind)
                await queue.add_event(
                    session, run.id, "error", str(exc)[:200], level="error", payload=payload
                )
                status = await queue.fail(
                    session, run.id, str(exc), retry_cap=DEFAULT_RETRY_CAP
                )
                await queue.add_event(
                    session,
                    run.id,
                    "finish",
                    f"执行异常（{status}）",
                    level="error",
                    payload={**payload, "status": status},
                )
            else:
                await _handle_result(session, run, subtask, deps, stats)
            await session.commit()

    return handle


async def _record_failure_kind(session: AsyncSession, run_id: str, kind: FailureKind) -> None:
    """把失败分类写进 run 终态 metadata（stats.failure_kind），前端只看枚举。"""
    row = await session.get(JobRun, run_id)
    if row is None:
        return
    row.stats = {**(row.stats or {}), "failure_kind": kind.value}
    await session.flush()


async def _handle_blocked(
    session: AsyncSession,
    run: JobRun,
    subtask: CollectSubtask,
    deps: CollectDeps,
    exc: FetchBlocked,
) -> None:
    """风控类拒绝：登录失效转人工 hold；其余走升级式冷却（1×/2×/4× 档位）。"""
    code = subtask.collector_code
    kind = exc.failure_kind
    await _record_failure_kind(session, run.id, kind)
    if kind is FailureKind.BLOCKED_LOGIN:
        await settings.add_login_hold(session, code, kind.value)
        await queue.add_event(
            session,
            run.id,
            "blocked",
            f"登录失效（{exc.status or '401/403'}）：转人工处理，解除前不再自动采集",
            level="error",
            payload={
                "collector": code,
                "failure_kind": kind.value,
                "status": exc.status,
            },
        )
        await queue.finish(session, run.id, status="failed", error=f"blocked:{exc}")
        await queue.add_event(
            session,
            run.id,
            "finish",
            "采集失败：登录态待人工处理",
            level="error",
            payload={"status": "failed", "failure_kind": kind.value},
        )
        return

    strike = await deps.cooldown.bump_strike(code)
    seconds = plan_cooldown_seconds(
        tier_seconds=cooldown_seconds_for(subtask.risk_level),
        strike=strike,
        retry_after=exc.retry_after,
    )
    await deps.cooldown.set(code, seconds)
    asset_id: str | None = None
    if exc.body:
        try:
            asset = await save_failure_snapshot(session, run, subtask, exc.body)
            asset_id = asset.id
        except Exception as snapshot_exc:  # 快照失败不能掩盖被封禁本身
            logger.bind(run_id=run.id, stage="snapshot").warning(
                "失败快照写入失败：{}", snapshot_exc
            )
    await queue.add_event(
        session,
        run.id,
        "blocked",
        f"平台被拒（{exc.status}），第 {strike} 次，冷却 {seconds // 60} 分钟",
        level="warning",
        payload={
            "collector": code,
            "failure_kind": kind.value,
            "strike": strike,
            "cooldown_seconds": seconds,
            "retry_after": exc.retry_after,
            "asset_id": asset_id,
        },
    )
    await queue.finish(session, run.id, status="failed", error=f"blocked:{exc}")
    await queue.add_event(
        session,
        run.id,
        "finish",
        "采集失败：平台被拒，已转入冷却",
        level="error",
        payload={"status": "failed", "failure_kind": kind.value},
    )


async def _handle_result(
    session: AsyncSession,
    run: JobRun,
    subtask: CollectSubtask,
    deps: CollectDeps,
    stats: dict[str, object],
) -> None:
    """正常结束后的空结果熔断判定。

    连续 N 轮「抓到页面但 0 条」说明选择器失效或被喂空壳页；此时直接熔断 48h，
    避免"每天抓空"的无效循环。抓到过数据则清零计数。
    """
    new = stats.get("new")
    if isinstance(new, int) and new > 0:
        from .transcription.auto import submit_after_collect

        accepted = await submit_after_collect(session, run=run, subtask=subtask)
        if accepted:
            await queue.add_event(
                session, run.id, "transcription_submitted",
                f"提交 {accepted} 条视频转写", payload={"count": accepted},
            )
    code = subtask.collector_code
    fetched = stats.get("fetched")
    if isinstance(fetched, int) and fetched > 0:
        await deps.cooldown.reset_empty_streak(code)
        return

    if stats.get("terminated_by") in ("deadline", "disabled"):
        return  # 墙钟截断/人工关停不算「抓到页面但 0 条」，不推进空页熔断

    streak = await deps.cooldown.bump_empty_streak(code)
    if streak < EMPTY_STREAK_THRESHOLD:
        await queue.add_event(
            session,
            run.id,
            "empty_result",
            f"本轮 0 条（连续第 {streak} 次），下一轮仍空将熔断",
            level="warning",
            payload={"collector": code, "empty_streak": streak},
        )
        return

    await deps.cooldown.set(code, MAX_COOLDOWN_SECONDS)
    await queue.add_event(
        session,
        run.id,
        "circuit_open",
        f"连续 {streak} 轮 0 条，判定解析失效/空壳页，熔断 {MAX_COOLDOWN_SECONDS // 3600} 小时",
        level="error",
        payload={"collector": code, "empty_streak": streak},
    )
