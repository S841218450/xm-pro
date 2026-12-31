"""采集模块接口测试：能力下发、计划 CRUD、手动触发、执行记录。"""

import httpx
import pytest

from app.core.http.error_codes import (
    COLLECT_FIELD_INVALID,
    DECISION_PLAN_NOT_FOUND,
)
from app.main import app
from app.modules.decision.cooldown import InMemoryCooldownStore, get_cooldown_store

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/decision"
PLAN = {
    "name": "政务政策采集",
    "mode": "backfill",
    "subtasks": [
        {
            "collector_code": "gx_gov",
            "keywords": ["补贴"],
            "params": {"sites": ["http://nynct.gxzf.gov.cn/zwgk/tzgg/"]},
            "fields": ["title", "source_url", "publish_time"],
            "max_pages_per_keyword": 2,
        }
    ],
}


async def _create(client: httpx.AsyncClient, headers: dict[str, str]) -> str:
    response = await client.post(f"{BASE}/plans", json=PLAN, headers=headers)
    assert response.status_code == 200, response.text
    return str(response.json()["data"]["id"])


async def test_collectors_catalog(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    response = await client.get(f"{BASE}/collectors", headers=admin_headers)

    assert response.status_code == 200
    codes = [item["code"] for item in response.json()["data"]]
    # 未实现/高风控采集器不下发
    assert codes == [
        "agri_info",
        "bilibili_reply",
        "bilibili_search",
        "caas_news",
        "fert_news",
        "gx_gov",
        "hui_nong",
        "moa_gov",
        "moa_index",
        "mofcom_local",
        "stats_agri_input",
        "weather_alarm",
    ]
    gov = next(item for item in response.json()["data"] if item["code"] == "gx_gov")
    assert gov["risk_level"] == "low"
    assert "sites" in gov["params_schema"]["properties"]
    assert gov["pacing"]["max_keywords"] == 10


async def test_create_and_read_plan(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    plan_id = await _create(client, admin_headers)

    detail = await client.get(f"{BASE}/plans/{plan_id}", headers=admin_headers)

    data = detail.json()["data"]
    assert data["name"] == "政务政策采集"
    assert data["subtask_count"] == 1
    assert data["subtasks"][0]["collector_name"] == "广西涉农政务站群"
    assert data["subtasks"][0]["max_pages_per_keyword"] == 2
    assert data["subtasks"][0]["daily_item_cap"] == 0  # low 档不限条目


async def test_create_rejects_missing_required_field(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    bad = {**PLAN, "subtasks": [{**PLAN["subtasks"][0], "fields": ["title"]}]}

    response = await client.post(f"{BASE}/plans", json=bad, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["code"] == COLLECT_FIELD_INVALID


async def test_update_plan_scalars(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    plan_id = await _create(client, admin_headers)

    response = await client.put(
        f"{BASE}/plans/{plan_id}", json={"name": "改名后的计划"}, headers=admin_headers
    )

    assert response.json()["data"]["name"] == "改名后的计划"
    assert response.json()["data"]["subtask_count"] == 1


async def test_trigger_enqueues_run(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    plan_id = await _create(client, admin_headers)

    response = await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)

    body = response.json()
    assert body["success"] is True
    assert len(body["data"]["run_ids"]) == 1
    run_id = body["data"]["run_ids"][0]

    runs = await client.get(f"{BASE}/runs?plan_id={plan_id}", headers=admin_headers)
    assert runs.json()["data"]["total"] == 1
    assert runs.json()["data"]["list"][0]["status"] == "pending"

    detail = await client.get(f"{BASE}/runs/{run_id}", headers=admin_headers)
    assert detail.json()["data"]["scope_key"] == "gx_gov"
    assert detail.json()["data"]["events"] == []


async def test_trigger_skips_when_cooldown_active(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    plan_id = await _create(client, admin_headers)
    cooldown = InMemoryCooldownStore()
    await cooldown.set("gx_gov", 600)
    app.dependency_overrides[get_cooldown_store] = lambda: cooldown
    try:
        response = await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)

        body = response.json()["data"]
        assert body["run_ids"] == []
        assert body["skipped"] == ["gx_gov"]
    finally:
        app.dependency_overrides.pop(get_cooldown_store, None)


async def test_disable_plan_blocks_trigger(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    plan_id = await _create(client, admin_headers)

    await client.delete(f"{BASE}/plans/{plan_id}", headers=admin_headers)
    detail = await client.get(f"{BASE}/plans/{plan_id}", headers=admin_headers)
    assert detail.json()["data"]["enabled"] is False

    response = await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)
    assert response.json()["code"] == DECISION_PLAN_NOT_FOUND


async def test_plan_list_paginates(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    await _create(client, admin_headers)
    await _create(client, admin_headers)

    response = await client.get(f"{BASE}/plans?page=2&page_size=1", headers=admin_headers)

    data = response.json()["data"]
    assert data["total"] == 2
    assert len(data["list"]) == 1
    assert data["page"] == 2


async def test_unknown_plan_returns_2005(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(f"{BASE}/plans/not-exists", headers=admin_headers)

    assert response.json()["code"] == DECISION_PLAN_NOT_FOUND


async def test_viewer_cannot_write(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    response = await client.post(f"{BASE}/plans", json=PLAN, headers=viewer_headers)

    assert response.status_code == 403
