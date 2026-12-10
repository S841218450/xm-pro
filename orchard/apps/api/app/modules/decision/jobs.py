"""采集任务处理器：把 pipeline 接到队列上（含冷却与失败退避）。

职责边界：consumer 只负责领取/续租/回收；本文件负责「一次采集 run 怎么跑、
被风控拒绝怎么办、抛错怎么退避」。业务编排仍在 pipeline。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.system import queue
from app.modules.system.models import JobRun

from . import pipeline
from .cooldown import CooldownStore, cooldown_seconds_for
from .execution.http_fetcher import FetchBlocked
from .models import CollectSubtask
from .pipeline import ExecuteContext, Fetcher, Parser

COLLECT_TYPE = "collect"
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
                await pipeline.execute_run(session, run, collector, ctx)
            except FetchBlocked as exc:
                seconds = cooldown_seconds_for(subtask.risk_level)
                await deps.cooldown.set(subtask.collector_code, seconds)
                await queue.add_event(
                    session,
                    run.id,
                    "blocked",
                    f"平台被拒（{exc.status}），冷却 {seconds // 60} 分钟",
                    level="warning",
                    payload={"collector": subtask.collector_code, "cooldown_seconds": seconds},
                )
                await queue.finish(session, run.id, status="failed", error=f"blocked:{exc}")
            except Exception as exc:
                await queue.add_event(
                    session, run.id, "error", str(exc)[:200], level="error"
                )
                await queue.fail(session, run.id, str(exc), retry_cap=DEFAULT_RETRY_CAP)
            await session.commit()

    return handle
