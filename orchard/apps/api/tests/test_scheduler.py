"""调度器生命周期测试：惰性创建、可启动/停止、重建任务不假装成功。"""

import pytest

from app.scheduler import (
    get_scheduler,
    reload_schedule,
    shutdown_scheduler,
    start_scheduler,
)

pytestmark = pytest.mark.asyncio


async def test_scheduler_lifecycle() -> None:
    shutdown_scheduler()  # 保证用例从干净状态开始
    start_scheduler()

    assert get_scheduler().running is True
    assert await reload_schedule() == 0  # 尚无调度表，返回真实任务数

    shutdown_scheduler()
    assert get_scheduler().running is False


async def test_start_is_idempotent() -> None:
    shutdown_scheduler()
    start_scheduler()
    start_scheduler()

    assert get_scheduler().running is True
    shutdown_scheduler()
