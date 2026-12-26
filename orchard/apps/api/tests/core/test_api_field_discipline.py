"""字段纪律：列表只给表格列、详情才给全量、轮询只给状态（接口规范 §3）。"""

import httpx
import pytest

pytestmark = pytest.mark.asyncio
BASE = "/api/admin/decision"

PLAN = {
    "name": "字段纪律校验",
    "mode": "backfill",
    "subtasks": [
        {
            "collector_code": "gx_gov",
            "keywords": ["补贴"],
            "params": {"sites": ["http://a.gov.cn"]},
            "fields": ["title", "source_url"],
        }
    ],
}

LIST_FIELDS = {
    "id",
    "name",
    "mode",
    "enabled",
    "target_kind",
    "window_from",
    "window_to",
    "subtask_count",
    "updated_at",
}
DETAIL_ONLY = {
    "interval_seconds",
    "retry_cap",
    "skip_probability",
    "remark",
    "target_intent",
    "created_at",
    "subtasks",
}


async def test_plan_list_only_returns_table_columns(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)

    response = await client.get(f"{BASE}/plans", headers=admin_headers)

    item = response.json()["data"]["list"][0]
    assert set(item) == LIST_FIELDS
    assert not (DETAIL_ONLY & set(item))  # 明细字段不得出现在列表


async def test_plan_detail_contains_business_fields(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)
    plan_id = created.json()["data"]["id"]

    detail = (await client.get(f"{BASE}/plans/{plan_id}", headers=admin_headers)).json()["data"]

    assert DETAIL_ONLY <= set(detail)
    assert len(detail["subtasks"]) == 1


async def test_run_status_only_returns_progress(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)
    plan_id = created.json()["data"]["id"]
    run_id = (
        await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)
    ).json()["data"]["run_ids"][0]

    response = await client.get(f"{BASE}/runs/{run_id}/status", headers=admin_headers)
    status = response.json()["data"]

    assert set(status) == {"status", "attempts", "finished_at", "stats"}
    assert status["status"] == "pending"


async def test_run_list_excludes_detail_fields(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    created = await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)
    plan_id = created.json()["data"]["id"]
    await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)

    rows = (await client.get(f"{BASE}/runs", headers=admin_headers)).json()["data"]["list"]

    assert rows
    # stats 是列表里真实消费的摘要列，保留；type/subtask_id/started_at 只在详情
    assert "stats" in rows[0]
    assert {"type", "subtask_id", "started_at"} & set(rows[0]) == set()


async def test_batch_status_returns_status_fields_only(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    """批量轮询：按 id 合并，字段仍只有状态类 + id。"""
    created = await client.post(f"{BASE}/plans", json=PLAN, headers=admin_headers)
    plan_id = created.json()["data"]["id"]
    run_id = (
        await client.post(f"{BASE}/plans/{plan_id}/trigger", headers=admin_headers)
    ).json()["data"]["run_ids"][0]

    response = await client.get(
        f"{BASE}/runs/statuses?ids={run_id},not-exists", headers=admin_headers
    )

    rows = response.json()["data"]
    assert len(rows) == 1  # 不存在的 id 被忽略
    assert set(rows[0]) == {"id", "status", "attempts", "finished_at", "stats"}
    assert rows[0]["id"] == run_id


async def test_batch_status_without_ids(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    response = await client.get(f"{BASE}/runs/statuses", headers=admin_headers)

    assert response.json()["data"] == []
