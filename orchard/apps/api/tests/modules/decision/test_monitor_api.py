"""采集监控接口测试：总览、开关持久化、按采集器触发、调度与 worker 尊重开关。"""

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    DECISION_COLLECT_DISABLED,
)
from app.modules.decision.cooldown import InMemoryCooldownStore
from app.modules.decision.jobs import CollectDeps, make_collect_handler
from app.modules.decision.models import CollectPlan, CollectSubtask
from app.modules.decision.ops.schedule import enqueue_due_plans
from app.modules.system import queue
from app.modules.system.models import JobRun

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/decision"

PLAN = {
    "name": "政务政策采集",
    "mode": "backfill",
    "window_from": "00:00",
    "window_to": "23:59",
    "subtasks": [
        {
            "collector_code": "gx_gov",
            "keywords": ["补贴"],
            "params": {"sites": ["http://nynct.gxzf.gov.cn/zwgk/tzgg/"]},
            "fields": ["title", "source_url"],
        }
    ],
}


async def _plan_row(session: AsyncSession, *, collector: str = "gx_gov") -> CollectPlan:
    plan = CollectPlan(
        name="测试计划",
        mode="continuous",
        window_from="00:00",
        window_to="23:59",
        skip_probability=0,
        enabled=True,
    )
    session.add(plan)
    await session.flush()
    session.add(
        CollectSubtask(
            plan_id=plan.id,
            collector_code=collector,
            collector_type="http_list",
            risk_level="low",
            keywords=["补贴"],
            params={},
            fields=["title", "source_url"],
        )
    )
    await session.flush()
    return plan


async def test_overview_defaults_to_all_enabled(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(f"{BASE}/monitor/overview", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["enabled"] is True
    assert data["disabled_collectors"] == []
    assert data["today"] == {
        "runs": 0,
        "succeeded": 0,
        "partial": 0,
        "failed": 0,
        "running": 0,
    }
    assert data["login_holds"] == []
    assert data["week"]["runs"] == 0
    codes = [channel["collector_code"] for channel in data["channels"]]
    assert codes == [
        "agri_info",
        "bilibili_reply",
        "bilibili_search",
        "caas_news",
        "fert_news",
        "gx_gov",
        "hui_nong",
        "jd_detail",
        "moa_gov",
        "moa_index",
        "mofcom_local",
        "pfsc_meta",
        "stats_agri_input",
        "weather_alarm",
    ]
    weather = next(ch for ch in data["channels"] if ch["collector_code"] == "weather_alarm")
    assert weather["available"] is True  # B5 落地后已可用
    pfsc = next(ch for ch in data["channels"] if ch["collector_code"] == "pfsc_meta")
    assert pfsc["available"] is False
    assert weather["last_status"] is None


async def test_switches_persist_and_validate(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    saved = await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": False, "disabled_collectors": ["hui_nong"]},
        headers=admin_headers,
    )
    assert saved.json()["data"]["enabled"] is False

    overview = await client.get(f"{BASE}/monitor/overview", headers=admin_headers)
    data = overview.json()["data"]
    assert data["enabled"] is False
    assert data["disabled_collectors"] == ["hui_nong"]
    hui_nong = next(ch for ch in data["channels"] if ch["collector_code"] == "hui_nong")
    assert hui_nong["enabled"] is False

    unknown = await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": True, "disabled_collectors": ["nope"]},
        headers=admin_headers,
    )
    assert unknown.json()["code"] == COLLECT_COLLECTOR_NOT_FOUND


async def test_trigger_collector_enqueues_and_blocks_when_disabled(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)
    assert created.status_code == 200, created.text

    triggered = await client.post(f"{BASE}/monitor/trigger/gx_gov", headers=admin_headers)
    assert triggered.json()["data"]["run_ids"], triggered.text
    assert triggered.json()["data"]["skipped"] == []

    off = await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": False, "disabled_collectors": []},
        headers=admin_headers,
    )
    assert off.status_code == 200
    blocked = await client.post(f"{BASE}/monitor/trigger/gx_gov", headers=admin_headers)
    assert blocked.json()["code"] == DECISION_COLLECT_DISABLED

    unknown = await client.post(f"{BASE}/monitor/trigger/nope", headers=admin_headers)
    assert unknown.json()["code"] == COLLECT_COLLECTOR_NOT_FOUND


async def test_scheduler_respects_switch(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        await _plan_row(session)
        await session.commit()

    await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": False, "disabled_collectors": []},
        headers=admin_headers,
    )
    async with session_factory() as session:
        created = await enqueue_due_plans(session, cooldown=InMemoryCooldownStore())
        await session.commit()
    assert created == []

    await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": True, "disabled_collectors": []},
        headers=admin_headers,
    )
    async with session_factory() as session:
        created = await enqueue_due_plans(session, cooldown=InMemoryCooldownStore())
        await session.commit()
    assert len(created) == 1


async def test_worker_cancels_queued_run_when_collection_disabled(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        plan = await _plan_row(session)
        subtask = (
            await session.scalars(
                select(CollectSubtask).where(CollectSubtask.plan_id == plan.id)
            )
        ).first()
        assert subtask is not None
        run = await queue.enqueue(
            session,
            type_="collect",
            payload={"subtask_id": subtask.id},
            scope_key="gx_gov",
        )
        await session.commit()
        run_id = run.id

    await client.put(
        f"{BASE}/monitor/switches",
        json={"enabled": False, "disabled_collectors": []},
        headers=admin_headers,
    )

    class _Never:
        async def fetch(self, target: object) -> str:
            raise AssertionError("关停后不应再抓取")

    async def _noop() -> None:
        return None

    handler = make_collect_handler(
        session_factory,
        CollectDeps(
            fetcher=_Never(),  # type: ignore[arg-type]
            parser=_Never(),  # type: ignore[arg-type]
            sleep=_noop,
            cooldown=InMemoryCooldownStore(),
        ),
    )
    async with session_factory() as session:
        run = await session.get(JobRun, run_id)
        assert run is not None
        await handler(run)
    async with session_factory() as session:
        finished = await session.get(JobRun, run_id)
        assert finished is not None
        assert finished.status == "canceled"
        assert finished.error == "采集已关闭"
