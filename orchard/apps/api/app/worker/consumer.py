"""队列消费循环：claim → 执行 → 续租 → 回收/退避（替代 ARQ）。

设计口径见[采集链路与 PG 队列](../../../../docs/决策/2026-12-10-采集链路与PG队列.md) §2：
- 队列就是 `job_run` 表，状态与业务同库；
- 长任务靠**续租**保活，进程消失后由 reaper 回收；
- 并发度由 `max_concurrent` 控制，平台内串行由 `claim` 的 `scope_key` 约束保证。
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import timedelta

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.utils import utc_now
from app.modules.system import queue
from app.modules.system.models import JobRun

Handler = Callable[[JobRun], Awaitable[None]]


@dataclass(frozen=True)
class ConsumerConfig:
    worker_id: str
    max_concurrent: int = 2
    poll_interval_seconds: float = 2.0
    lease_seconds: int = 180
    renew_interval_seconds: float = 30.0
    types: tuple[str, ...] = ("collect",)


@dataclass
class JobConsumer:
    session_factory: async_sessionmaker[AsyncSession]
    config: ConsumerConfig
    handlers: dict[str, Handler] = field(default_factory=dict)

    async def run_once(self) -> bool:
        """领取并执行一个任务（测试与手动排查用）；没有可领取任务返回 False。"""
        async with self.session_factory() as session:
            run = await queue.claim(
                session,
                worker_id=self.config.worker_id,
                lease_seconds=self.config.lease_seconds,
                max_concurrent=self.config.max_concurrent,
                type_=self.config.types[0] if len(self.config.types) == 1 else None,
            )
            if run is None:
                await session.rollback()
                return False
            await queue.add_event(session, run.id, "claim", f"worker {self.config.worker_id} 领取")
            await session.commit()

        await self._run_with_renewal(run)
        return True

    async def run_forever(self, stop: asyncio.Event | None = None) -> None:
        """常驻循环：并发上限内持续领取，回收僵尸任务。"""
        stop = stop or asyncio.Event()
        semaphore = asyncio.Semaphore(self.config.max_concurrent)
        logger.bind(component="worker").info(
            "消费循环启动 worker={} 并发={}", self.config.worker_id, self.config.max_concurrent
        )
        while not stop.is_set():
            await self._reap()
            claimed = await self._claim_one(semaphore)
            if not claimed:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=self.config.poll_interval_seconds)
                except TimeoutError:
                    pass
        logger.bind(component="worker").info("消费循环退出 worker={}", self.config.worker_id)

    async def _claim_one(self, semaphore: asyncio.Semaphore) -> bool:
        await semaphore.acquire()
        try:
            async with self.session_factory() as session:
                run = await queue.claim(
                    session,
                    worker_id=self.config.worker_id,
                    lease_seconds=self.config.lease_seconds,
                    max_concurrent=self.config.max_concurrent,
                    type_=self.config.types[0] if len(self.config.types) == 1 else None,
                )
                if run is None:
                    await session.rollback()
                    semaphore.release()
                    return False
                await queue.add_event(
                    session, run.id, "claim", f"worker {self.config.worker_id} 领取"
                )
                await session.commit()
        except Exception:
            semaphore.release()
            raise

        task = asyncio.create_task(self._run_with_renewal(run))
        task.add_done_callback(lambda _t: semaphore.release())
        return True

    async def _run_with_renewal(self, run: JobRun) -> None:
        """执行任务，并在执行期间持续续租。"""
        stop = asyncio.Event()
        renew_task = asyncio.create_task(self._renew_loop(run.id, stop))
        try:
            handler = self.handlers.get(run.type)
            if handler is None:
                logger.bind(run_id=run.id).error("没有注册处理器：type={}", run.type)
                async with self.session_factory() as session:
                    await queue.finish(
                        session, run.id, status="failed", error=f"无处理器:{run.type}"
                    )
                    await session.commit()
                return
            await handler(run)
        except Exception as exc:  # 处理器未兜住的异常：按失败退避，不让循环退出
            logger.bind(run_id=run.id).opt(exception=exc).error("任务执行异常")
            async with self.session_factory() as session:
                await queue.fail(session, run.id, str(exc))
                await session.commit()
        finally:
            stop.set()
            await renew_task

    async def _renew_loop(self, run_id: str, stop: asyncio.Event) -> None:
        interval = self.config.renew_interval_seconds
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
                return
            except TimeoutError:
                pass
            async with self.session_factory() as session:
                renewed = await queue.renew(
                    session,
                    run_id,
                    self.config.worker_id,
                    lease_seconds=self.config.lease_seconds,
                )
                await session.commit()
            if not renewed:
                logger.bind(run_id=run_id).warning("续租失败（租约已被回收）")
                return

    async def _reap(self) -> None:
        """回收租约过期的任务；顺带把长时间没动静的 running 放回队列。"""
        async with self.session_factory() as session:
            reaped = await queue.reap(session, now=utc_now() + timedelta(seconds=0))
            if reaped:
                logger.bind(component="worker").warning("回收僵尸任务 {} 条", reaped)
            await session.commit()
