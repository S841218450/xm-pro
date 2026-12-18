"""production 模块端到端测试：计划/排产/巡园/用药施肥记录的 CRUD、校验与权限。"""

import httpx
import pytest

from app.core.http.error_codes import (
    AUTH_FORBIDDEN,
    PROD_PLAN_HAS_TASKS,
    PROD_PLAN_NOT_FOUND,
    PROD_RECORD_NOT_FOUND,
    PROD_REF_NOT_FOUND,
    PROD_SCOUTING_NOT_FOUND,
    PROD_TASK_NOT_FOUND,
    PROD_TIME_RANGE_INVALID,
    VALIDATION_ERROR,
)

pytestmark = pytest.mark.asyncio

BASE = "/api/admin/production"
PLANS = f"{BASE}/plans"
TASKS = f"{BASE}/tasks"
SCOUTING = f"{BASE}/scouting-records"
RECORDS = f"{BASE}/work-records"
FARMS = "/api/admin/masterdata/farms"
PLOTS = "/api/admin/masterdata/plots"
EMPLOYEES = "/api/admin/masterdata/employees"

START = "2026-03-01T00:00:00+08:00"
END = "2026-06-01T00:00:00+08:00"


async def _create_plot(
    client: httpx.AsyncClient, headers: dict[str, str], farm_name: str = "东山坡果园"
) -> tuple[str, str]:
    farm = (
        await client.post(FARMS, json={"name": farm_name}, headers=headers)
    ).json()["data"]
    plot = (
        await client.post(
            PLOTS,
            json={"farm_id": farm["id"], "name": "一号地", "area_mu": "8.00"},
            headers=headers,
        )
    ).json()["data"]
    return farm["id"], plot["id"]


async def _create_plan(
    client: httpx.AsyncClient, headers: dict[str, str], plot_id: str
) -> dict:
    resp = await client.post(
        PLANS,
        json={
            "plot_id": plot_id,
            "season": "2026春",
            "title": "春季管理计划",
            "start_at": START,
            "end_at": END,
        },
        headers=headers,
    )
    assert resp.json()["success"] is True, resp.text
    return resp.json()["data"]


async def test_plan_crud_and_validation(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm_id, plot_id = await _create_plot(client, admin_headers)

    plan = await _create_plan(client, admin_headers, plot_id)
    assert plan["id"].startswith("2001")
    assert plan["farm_id"] == farm_id
    assert plan["plot_id"] == plot_id
    assert plan["season"] == "2026春"

    # 列表只给表格列 + 主键，不塞 remark/created_at/farm_id
    listed = (
        await client.get(PLANS, params={"season": "2026春"}, headers=admin_headers)
    ).json()["data"]
    assert listed["total"] == 1
    item = listed["list"][0]
    assert set(item) == {
        "id",
        "plot_id",
        "season",
        "title",
        "start_at",
        "end_at",
        "updated_at",
    }

    # 详情给出全量字段
    detail = (await client.get(f"{PLANS}/{plan['id']}", headers=admin_headers)).json()["data"]
    assert detail["farm_id"] == farm_id
    assert "remark" in detail and "created_at" in detail

    # 更新
    resp = await client.put(
        f"{PLANS}/{plan['id']}",
        json={"title": "春季管理计划（修订）", "remark": "补一次叶面肥"},
        headers=admin_headers,
    )
    assert resp.json()["data"]["title"] == "春季管理计划（修订）"
    assert resp.json()["data"]["remark"] == "补一次叶面肥"

    # 时间范围非法
    resp = await client.post(
        PLANS,
        json={
            "plot_id": plot_id,
            "season": "2026秋",
            "title": "反向计划",
            "start_at": END,
            "end_at": START,
        },
        headers=admin_headers,
    )
    assert resp.json()["code"] == PROD_TIME_RANGE_INVALID

    # 地块引用不存在
    resp = await client.post(
        PLANS,
        json={
            "plot_id": "no-such-plot",
            "season": "2026秋",
            "title": "无效地块计划",
            "start_at": START,
            "end_at": END,
        },
        headers=admin_headers,
    )
    assert resp.json()["code"] == PROD_REF_NOT_FOUND

    # 删除
    resp = await client.delete(f"{PLANS}/{plan['id']}", headers=admin_headers)
    assert resp.json()["success"] is True
    resp = await client.get(f"{PLANS}/{plan['id']}", headers=admin_headers)
    assert resp.json()["code"] == PROD_PLAN_NOT_FOUND


async def test_plan_delete_blocked_by_tasks(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    _, plot_id = await _create_plot(client, admin_headers)
    plan = await _create_plan(client, admin_headers, plot_id)
    task = (
        await client.post(
            TASKS,
            json={
                "plan_id": plan["id"],
                "plot_id": plot_id,
                "type": "spray",
                "title": "打药",
                "planned_at": START,
            },
            headers=admin_headers,
        )
    ).json()["data"]

    resp = await client.delete(f"{PLANS}/{plan['id']}", headers=admin_headers)
    assert resp.json()["code"] == PROD_PLAN_HAS_TASKS

    await client.delete(f"{TASKS}/{task['id']}", headers=admin_headers)
    resp = await client.delete(f"{PLANS}/{plan['id']}", headers=admin_headers)
    assert resp.json()["success"] is True


async def test_task_crud_and_refs(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm_id, plot_id = await _create_plot(client, admin_headers)
    plan = await _create_plan(client, admin_headers, plot_id)
    employee = (
        await client.post(
            EMPLOYEES,
            json={"name": "李四", "phone": "13800000001", "role": "果树管理"},
            headers=admin_headers,
        )
    ).json()["data"]

    resp = await client.post(
        TASKS,
        json={
            "plan_id": plan["id"],
            "plot_id": plot_id,
            "type": "spray",
            "title": "叶面喷施",
            "assignee_id": employee["id"],
            "planned_at": START,
        },
        headers=admin_headers,
    )
    task = resp.json()["data"]
    assert task["id"].startswith("2002")
    assert task["farm_id"] == farm_id
    assert task["status"] == "planned"
    assert task["assignee_id"] == employee["id"]

    listed = (
        await client.get(
            TASKS,
            params={"status": "planned", "assignee_id": employee["id"], "type": "spray"},
            headers=admin_headers,
        )
    ).json()["data"]
    assert listed["total"] == 1
    assert set(listed["list"][0]) == {
        "id",
        "plan_id",
        "plot_id",
        "type",
        "title",
        "assignee_id",
        "planned_at",
        "status",
        "progress",
        "updated_at",
    }

    detail = (await client.get(f"{TASKS}/{task['id']}", headers=admin_headers)).json()["data"]
    assert detail["farm_id"] == farm_id
    assert "remark" in detail and "created_at" in detail

    # 更新为完成并取消负责人
    resp = await client.put(
        f"{TASKS}/{task['id']}",
        json={"status": "done", "assignee_id": None},
        headers=admin_headers,
    )
    data = resp.json()["data"]
    assert data["status"] == "done"
    assert data["assignee_id"] is None

    # 引用校验：计划/员工/地块不存在
    for bad in (
        {"plan_id": "no-plan"},
        {"assignee_id": "no-employee"},
        {"plot_id": "no-plot"},
    ):
        payload = {
            "plot_id": plot_id,
            "type": "irrigate",
            "title": "引用校验",
            "planned_at": START,
            **bad,
        }
        resp = await client.post(TASKS, json=payload, headers=admin_headers)
        assert resp.json()["code"] == PROD_REF_NOT_FOUND

    await client.delete(f"{TASKS}/{task['id']}", headers=admin_headers)
    resp = await client.get(f"{TASKS}/{task['id']}", headers=admin_headers)
    assert resp.json()["code"] == PROD_TASK_NOT_FOUND


async def test_scouting_record_crud(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm_id, plot_id = await _create_plot(client, admin_headers)

    resp = await client.post(
        SCOUTING,
        json={
            "plot_id": plot_id,
            "found_at": START,
            "issue_type": "叶斑病",
            "severity": "high",
            "note": "东侧三行较重",
        },
        headers=admin_headers,
    )
    record = resp.json()["data"]
    assert record["id"].startswith("2004")
    assert record["farm_id"] == farm_id
    assert record["severity"] == "high"

    listed = (
        await client.get(SCOUTING, params={"severity": "high"}, headers=admin_headers)
    ).json()["data"]
    assert listed["total"] == 1
    assert set(listed["list"][0]) == {
        "id",
        "plot_id",
        "found_at",
        "issue_type",
        "severity",
        "updated_at",
    }

    resp = await client.put(
        f"{SCOUTING}/{record['id']}",
        json={"severity": "medium", "note": "已安排复查"},
        headers=admin_headers,
    )
    assert resp.json()["data"]["severity"] == "medium"

    # 严重度非法走参数校验
    resp = await client.put(
        f"{SCOUTING}/{record['id']}",
        json={"severity": "urgent"},
        headers=admin_headers,
    )
    assert resp.json()["code"] == VALIDATION_ERROR

    await client.delete(f"{SCOUTING}/{record['id']}", headers=admin_headers)
    resp = await client.get(f"{SCOUTING}/{record['id']}", headers=admin_headers)
    assert resp.json()["code"] == PROD_SCOUTING_NOT_FOUND


async def test_work_record_crud_kinds_and_farm_derivation(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm_id, plot_id = await _create_plot(client, admin_headers)
    farm2_id, plot2_id = await _create_plot(client, admin_headers, farm_name="南坡果园")

    pesticide = (
        await client.post(
            RECORDS,
            json={
                "plot_id": plot_id,
                "kind": "pesticide",
                "material_name": "代森锰锌",
                "quantity": "1.250",
                "unit": "kg",
                "operated_at": START,
                "note": "雨后补喷",
            },
            headers=admin_headers,
        )
    ).json()["data"]
    assert pesticide["id"].startswith("2003")
    assert pesticide["farm_id"] == farm_id
    assert pesticide["quantity"] == "1.250"

    fertilizer = (
        await client.post(
            RECORDS,
            json={
                "plot_id": plot_id,
                "kind": "fertilizer",
                "material_name": "复合肥",
                "quantity": "20.000",
                "unit": "kg",
                "operated_at": END,
            },
            headers=admin_headers,
        )
    ).json()["data"]
    assert fertilizer["kind"] == "fertilizer"

    listed = (
        await client.get(RECORDS, params={"kind": "pesticide"}, headers=admin_headers)
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["list"][0]["id"] == pesticide["id"]
    assert set(listed["list"][0]) == {
        "id",
        "plot_id",
        "kind",
        "material_name",
        "quantity",
        "unit",
        "amount",
        "operated_at",
        "updated_at",
    }

    # 更换地块：farm_id 必须跟着地块重新推导
    resp = await client.put(
        f"{RECORDS}/{pesticide['id']}",
        json={"plot_id": plot2_id, "quantity": "2.000"},
        headers=admin_headers,
    )
    moved = resp.json()["data"]
    assert moved["farm_id"] == farm2_id
    assert moved["plot_id"] == plot2_id
    assert moved["quantity"] == "2.000"

    # 用量必须为正
    resp = await client.post(
        RECORDS,
        json={
            "plot_id": plot_id,
            "kind": "fertilizer",
            "material_name": "复合肥",
            "quantity": "0",
            "unit": "kg",
            "operated_at": END,
        },
        headers=admin_headers,
    )
    assert resp.json()["code"] == VALIDATION_ERROR

    await client.delete(f"{RECORDS}/{pesticide['id']}", headers=admin_headers)
    resp = await client.get(f"{RECORDS}/{pesticide['id']}", headers=admin_headers)
    assert resp.json()["code"] == PROD_RECORD_NOT_FOUND


async def test_production_permission_required(
    client: httpx.AsyncClient, viewer_headers: dict[str, str]
) -> None:
    resp = await client.get(PLANS, headers=viewer_headers)
    assert resp.status_code == 403
    assert resp.json()["code"] == AUTH_FORBIDDEN
